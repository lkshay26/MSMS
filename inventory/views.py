from decimal import Decimal, InvalidOperation
import json
import logging
import uuid

from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Sum, Q, F, ExpressionWrapper, fields
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone

from .models import Medicine, Supplier, Sale, SaleItem
from .forms import MedicineForm

logger = logging.getLogger(__name__)


# --- Helper: Unique Financial-Year Invoice Number ---
def build_invoice_number(sale_id, sale_date=None):
    """Generates a unique invoice number in FY format (e.g., MSMS-2627-00001)."""
    dt = timezone.localtime(sale_date) if sale_date else timezone.localtime()
    fy_start = dt.year if dt.month >= 4 else dt.year - 1
    fy_end = (fy_start + 1) % 100
    return f"MSMS-{fy_start % 100:02d}{fy_end:02d}-{sale_id:05d}"


# --- Inventory Dashboard View ---
@login_required
def inventory_dashboard(request):
    """Displays key inventory metrics, sales summary, and low stock/expiry warnings."""
    LOW_STOCK_THRESHOLD = 50
    EXPIRY_WINDOW_DAYS = 90

    today = timezone.localdate()
    expiry_date_limit = today + timezone.timedelta(days=EXPIRY_WINDOW_DAYS)

    low_stock_items = Medicine.objects.filter(quantity__lte=LOW_STOCK_THRESHOLD).order_by('quantity')

    expiring_soon_items = Medicine.objects.filter(
        Q(expiry_date__lte=expiry_date_limit) & Q(quantity__gt=0)
    ).order_by('expiry_date')

    total_items = Medicine.objects.count()
    total_quantity = Medicine.objects.aggregate(Sum('quantity'))['quantity__sum'] or 0
    total_value = Medicine.objects.aggregate(
        total=Sum(ExpressionWrapper(F('quantity') * F('unit_price'), output_field=fields.DecimalField()))
    )['total'] or Decimal('0.00')

    start_of_today = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    daily_sales_total = Sale.objects.filter(
        sale_date__gte=start_of_today
    ).aggregate(Sum('total_amount'))['total_amount__sum'] or Decimal('0.00')

    seven_days_ago = start_of_today - timezone.timedelta(days=7)
    weekly_sales_total = Sale.objects.filter(
        sale_date__gte=seven_days_ago
    ).aggregate(Sum('total_amount'))['total_amount__sum'] or Decimal('0.00')

    thirty_days_ago = start_of_today - timezone.timedelta(days=30)
    top_selling_items = SaleItem.objects.filter(
        sale__sale_date__gte=thirty_days_ago
    ).values('medicine__name').annotate(
        total_qty_sold=Sum('quantity_sold'),
        total_revenue=Sum(F('quantity_sold') * F('price_at_sale'))
    ).order_by('-total_qty_sold')[:5]

    context = {
        'low_stock': low_stock_items,
        'low_stock_count': low_stock_items.count(),
        'expiring_soon': expiring_soon_items,
        'expiring_count': expiring_soon_items.count(),
        'total_unique_items': total_items,
        'total_quantity_in_stock': total_quantity,
        'total_inventory_value': total_value,
        'daily_sales': daily_sales_total,
        'weekly_sales': weekly_sales_total,
        'top_selling': top_selling_items,
        'all_medicines': Medicine.objects.all().order_by('name'),
    }

    return render(request, 'inventory/dashboard.html', context)


# --- Add New Medicine View ---
@login_required
def add_medicine(request):
    """Handles adding a new medicine product to the inventory."""
    if request.method == 'POST':
        form = MedicineForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('inventory_dashboard')
    else:
        form = MedicineForm()

    return render(request, 'inventory/add_medicine.html', {'form': form})


# --- Sales Helpers ---
def parse_cart_items(raw_item_data):
    """Parse and validate cart JSON into an aggregated {medicine_id: qty} dict."""
    if not raw_item_data:
        raise ValidationError('No items in the cart.')

    try:
        item_data = json.loads(raw_item_data)
    except (TypeError, json.JSONDecodeError):
        raise ValidationError('Invalid cart data provided.')

    if not isinstance(item_data, list) or not item_data:
        raise ValidationError('No items in the cart.')

    aggregated = {}
    for item in item_data:
        if not isinstance(item, dict):
            raise ValidationError('Invalid item format in cart.')
        try:
            medicine_id = int(item.get('id'))
            quantity_sold = int(item.get('qty'))
        except (TypeError, ValueError):
            raise ValidationError('Invalid medicine ID or quantity.')

        if quantity_sold <= 0:
            raise ValidationError('Quantity must be greater than zero.')

        aggregated[medicine_id] = aggregated.get(medicine_id, 0) + quantity_sold

    return aggregated


def finalize_sale_transaction(
    aggregated_items,
    cashier=None,
    payment_method='cash',
    amount_paid=None,
    idempotency_key=None,
):
    """
    Atomically validates expiry and stock, locks rows, deducts inventory via
    Medicine.sell_stock(), generates a unique invoice number, and stores immutable
    SaleItem snapshots. Rolls back completely on any failure.
    """
    valid_methods = {'cash', 'upi', 'card'}
    payment_method = (payment_method or 'cash').strip().lower()
    if payment_method not in valid_methods:
        raise ValidationError('Invalid payment method selected.')

    cashier_user = cashier if (cashier and getattr(cashier, 'is_authenticated', False)) else None

    with transaction.atomic():
        total_sale_amount = Decimal('0.00')
        sale_items_to_create = []
        new_sale = Sale.objects.create(
            total_amount=Decimal('0.00'),
            cashier=cashier_user,
            payment_method=payment_method,
            amount_paid=Decimal('0.00'),
            change_due=Decimal('0.00'),
            idempotency_key=idempotency_key,
        )

        # Lock rows in sorted ID order to prevent deadlocks and overselling
        for medicine_id in sorted(aggregated_items.keys()):
            quantity_sold = aggregated_items[medicine_id]
            try:
                medicine = Medicine.objects.select_for_update().get(id=medicine_id)
            except Medicine.DoesNotExist:
                raise ValidationError(f'Medicine with ID {medicine_id} not found.')

            medicine.sell_stock(quantity_sold)

            item_price = medicine.unit_price
            total_sale_amount += item_price * quantity_sold

            sale_items_to_create.append(
                SaleItem(
                    sale=new_sale,
                    medicine=medicine,
                    medicine_name=medicine.name,
                    batch_no=medicine.batch_no,
                    expiry_date=medicine.expiry_date,
                    quantity_sold=quantity_sold,
                    price_at_sale=item_price,
                )
            )

        if payment_method == 'cash':
            if amount_paid is None or str(amount_paid).strip() == '':
                raise ValidationError('Please enter the cash amount received.')
            try:
                tendered = Decimal(str(amount_paid))
                if not tendered.is_finite() or tendered < Decimal('0.00'):
                    raise ValidationError('Invalid cash amount entered.')
                if tendered >= Decimal('100000000'):
                    raise ValidationError('Cash amount exceeds supported maximum.')
                rounded = tendered.quantize(Decimal('0.01'))
                if tendered != rounded:
                    raise ValidationError('Cash amount can have at most 2 decimal places.')
                tendered = rounded
            except (InvalidOperation, ValueError):
                raise ValidationError('Invalid cash amount entered.')

            if tendered < total_sale_amount:
                raise ValidationError(
                    f'Amount received (₹{tendered:.2f}) is less than total (₹{total_sale_amount:.2f}).'
                )
            saved_amount_paid = tendered
            change_due = tendered - total_sale_amount
        else:
            saved_amount_paid = total_sale_amount
            change_due = Decimal('0.00')

        SaleItem.objects.bulk_create(sale_items_to_create)
        new_sale.invoice_number = build_invoice_number(new_sale.id, new_sale.sale_date)
        new_sale.total_amount = total_sale_amount
        new_sale.amount_paid = saved_amount_paid
        new_sale.change_due = change_due
        new_sale.save(update_fields=['invoice_number', 'total_amount', 'amount_paid', 'change_due'])

    return new_sale, change_due


# --- POS & Sale Finalization View ---
@login_required
def process_sale(request):
    """
    GET: Renders the POS interface.
    POST: Finalizes a confirmed sale submitted from payment_page.html.
    """
    if request.method == 'POST':
        raw_token = request.POST.get('checkout_token', '').strip()
        try:
            checkout_token = uuid.UUID(raw_token).hex
        except (ValueError, AttributeError):
            messages.error(request, 'Invalid checkout token. Please start the sale again.')
            return redirect('process_sale')

        # Handle Back-button / repeated form submissions safely
        existing_sale = Sale.objects.filter(idempotency_key=checkout_token).first()
        if existing_sale:
            if not (request.user.is_superuser or existing_sale.cashier_id == request.user.id):
                return HttpResponseForbidden('You do not have permission to access this transaction.')
            if existing_sale.invoice_number:
                messages.info(request, 'This sale was already completed. Showing the existing invoice.')
                return redirect('sale_invoice', invoice_number=existing_sale.invoice_number)
            messages.error(request, 'This sale was already submitted.')
            return redirect('process_sale')

        raw_item_data = request.POST.get('item_data', '')
        payment_method = request.POST.get('payment_method', 'cash')
        amount_paid = request.POST.get('amount_paid', '').strip() or None

        try:
            aggregated_items = parse_cart_items(raw_item_data)
            new_sale, change_due = finalize_sale_transaction(
                aggregated_items,
                cashier=request.user,
                payment_method=payment_method,
                amount_paid=amount_paid,
                idempotency_key=checkout_token,
            )
        except IntegrityError:
            # Concurrent duplicate request hit the unique idempotency_key constraint
            existing_sale = Sale.objects.filter(idempotency_key=checkout_token).first()
            if existing_sale and existing_sale.invoice_number:
                if not (request.user.is_superuser or existing_sale.cashier_id == request.user.id):
                    return HttpResponseForbidden('You do not have permission to access this transaction.')
                messages.info(request, 'This sale was already completed. Showing the existing invoice.')
                return redirect('sale_invoice', invoice_number=existing_sale.invoice_number)
            messages.error(request, 'Could not complete the sale due to a duplicate request. Please retry.')
            return redirect('process_sale')
        except ValidationError as exc:
            messages.error(request, f"Sale failed: {'; '.join(exc.messages)}")
            return redirect('process_sale')
        except Exception:
            logger.exception('Unexpected error during sale checkout by user_id=%s', request.user.id)
            messages.error(request, 'An unexpected error occurred. No stock was deducted. Please try again.')
            return redirect('process_sale')

        method_label = new_sale.get_payment_method_display()
        msg = f'Invoice {new_sale.invoice_number} completed! Total: ₹{new_sale.total_amount:.2f} | Method: {method_label}'
        if new_sale.payment_method == 'cash':
            msg += f' | Change Due: ₹{change_due:.2f}'
        messages.success(request, msg)
        return redirect('sale_invoice', invoice_number=new_sale.invoice_number)

    return render(request, 'inventory/pos_interface.html', {'medicines': Medicine.objects.all()})


# --- Payment Confirmation Page View ---
@login_required
def payment_page(request):
    """Receives cart items via POST, verifies prices/stock/expiry, and renders payment confirmation."""
    if request.method != 'POST':
        return redirect('process_sale')

    raw_item_data = request.POST.get('item_data', '')
    try:
        aggregated_items = parse_cart_items(raw_item_data)
    except ValidationError as exc:
        messages.error(request, '; '.join(exc.messages))
        return redirect('process_sale')

    medicines = Medicine.objects.in_bulk(aggregated_items.keys())
    cart_summary = []
    grand_total = Decimal('0.00')
    normalized_items = []

    for medicine_id, qty in aggregated_items.items():
        medicine = medicines.get(medicine_id)
        if not medicine:
            messages.error(request, f'Medicine with ID {medicine_id} was not found.')
            return redirect('process_sale')
        if medicine.is_expired:
            messages.error(
                request,
                f'Cannot sell expired medicine: {medicine.name} '
                f'(Batch {medicine.batch_no}, expired on {medicine.expiry_date}).'
            )
            return redirect('process_sale')
        if medicine.quantity < qty:
            messages.error(
                request,
                f'Insufficient stock for {medicine.name} (Batch {medicine.batch_no}). '
                f'Available: {medicine.quantity}.'
            )
            return redirect('process_sale')

        subtotal = medicine.unit_price * qty
        grand_total += subtotal

        cart_summary.append({
            'id': medicine.id,
            'name': medicine.name,
            'batch_no': medicine.batch_no,
            'expiry_date': medicine.expiry_date,
            'unit_price': medicine.unit_price,
            'qty': qty,
            'subtotal': subtotal,
        })
        normalized_items.append({'id': medicine.id, 'qty': qty})

    return render(
        request,
        'inventory/payment_page.html',
        {
            'cart_summary': cart_summary,
            'grand_total': grand_total,
            'item_data_json': json.dumps(normalized_items),
            'checkout_token': uuid.uuid4().hex,
        },
    )


# --- Printable Invoice View ---
@login_required
def sale_invoice(request, invoice_number):
    """Displays a printable invoice for authorized users (owning cashier or superuser)."""
    sale = get_object_or_404(Sale.objects.select_related('cashier'), invoice_number=invoice_number)

    if not (request.user.is_superuser or sale.cashier_id == request.user.id):
        return HttpResponseForbidden('You do not have permission to view this invoice.')

    sale_items = list(sale.saleitem_set.select_related('medicine').all())

    total_units = 0
    for item in sale_items:
        item.subtotal = item.price_at_sale * item.quantity_sold
        total_units += item.quantity_sold

    return render(
        request,
        'inventory/invoice.html',
        {
            'sale': sale,
            'sale_items': sale_items,
            'total_units': total_units,
        },
    )


# --- Search API ---
@login_required
def search_medicine_api(request):
    """API endpoint to search medicines by name, generic name, or batch number."""
    query = request.GET.get('q', '').strip()[:100]
    if len(query) < 2:
        return JsonResponse([], safe=False)

    today = timezone.localdate()
    medicines = Medicine.objects.filter(
        Q(name__icontains=query)
        | Q(generic_name__icontains=query)
        | Q(batch_no__icontains=query)
    ).values(
        'id', 'name', 'generic_name', 'batch_no', 'unit_price', 'quantity', 'expiry_date'
    )[:25]

    results = []
    for med in medicines:
        exp_date = med['expiry_date']
        med['is_expired'] = bool(exp_date and exp_date < today)
        med['expiry_date'] = exp_date.isoformat() if exp_date else ''
        results.append(med)

    return JsonResponse(results, safe=False)


def is_superuser(user):
    """Checks if the given user is a superuser."""
    return user.is_superuser


# Staff User Creation
@login_required
@user_passes_test(is_superuser, login_url='/login/')
def create_user(request):
    """Handles the creation of new staff user accounts."""
    from .forms import StaffUserCreationForm
    from django.contrib.auth.models import User

    if request.method == 'POST':
        form = StaffUserCreationForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('inventory_dashboard')
    else:
        form = StaffUserCreationForm()

    context = {
        'form': form,
        'staff_users': User.objects.filter(is_superuser=False).order_by('username')
    }
    return render(request, 'inventory/create_user.html', context)