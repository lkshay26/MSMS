from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


# --- Supplier Model ---
class Supplier(models.Model):
    """Stores details about the medicine supplier."""
    name = models.CharField(max_length=200, unique=True)
    contact_person = models.CharField(max_length=100, blank=True)
    phone = models.CharField(max_length=15)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)

    def __str__(self):
        return self.name

    class Meta:
        app_label = 'inventory'


# --- Medicine Model (Core Inventory) ---
class Medicine(models.Model):
    """Stores details about each unique medicine product."""
    name = models.CharField(max_length=200, unique=True)
    generic_name = models.CharField(max_length=200, blank=True)
    batch_no = models.CharField(max_length=50, unique=True)
    description = models.TextField(blank=True)
    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))]
    )
    quantity = models.IntegerField(
        validators=[MinValueValidator(0)]
    )
    expiry_date = models.DateField()
    supplier = models.ForeignKey(Supplier, on_delete=models.SET_NULL, null=True)

    def __str__(self):
        return f"{self.name} ({self.batch_no})"

    class Meta:
        ordering = ['-expiry_date', 'name']

    @property
    def is_expired(self):
        """Returns True if the medicine's expiry date is before today."""
        return bool(self.expiry_date and self.expiry_date < timezone.localdate())

    def sell_stock(self, quantity_sold):
        """Validates expiry and stock, then reduces quantity after a successful sale."""
        if quantity_sold <= 0:
            raise ValidationError("Quantity sold must be greater than zero.")

        if self.is_expired:
            raise ValidationError(
                f"Cannot sell expired medicine: {self.name} "
                f"(Batch {self.batch_no}, expired on {self.expiry_date})."
            )

        if self.quantity < quantity_sold:
            raise ValidationError(
                f"Insufficient stock for {self.name}. Available: {self.quantity}"
            )

        self.quantity -= quantity_sold
        self.save(update_fields=['quantity'])


# --- Sales Transaction Model ---
class Sale(models.Model):
    """Records a single sales transaction."""
    PAYMENT_METHOD_CHOICES = [
        ('cash', 'Cash'),
        ('upi', 'UPI'),
        ('card', 'Card'),
    ]

    invoice_number = models.CharField(
        max_length=32,
        unique=True,
        null=True,
        blank=True,
        editable=False,
    )
    idempotency_key = models.CharField(
        max_length=64,
        unique=True,
        null=True,
        blank=True,
        editable=False,
    )
    sale_date = models.DateTimeField(auto_now_add=True)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    cashier = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='processed_sales',
    )
    payment_method = models.CharField(
        max_length=10,
        choices=PAYMENT_METHOD_CHOICES,
        default='cash',
    )
    amount_paid = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
    )
    change_due = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
    )

    def __str__(self):
        label = self.invoice_number or f"Sale #{self.id}"
        return f"{label} on {self.sale_date.strftime('%Y-%m-%d')}"


# --- Sale Item (Details of what was sold) ---
class SaleItem(models.Model):
    """Immutable snapshot of medicine items included in a specific sale."""
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE)
    medicine = models.ForeignKey(Medicine, on_delete=models.PROTECT)
    medicine_name = models.CharField(max_length=200, blank=True, default='')
    batch_no = models.CharField(max_length=50, blank=True, default='')
    expiry_date = models.DateField(null=True, blank=True)
    quantity_sold = models.IntegerField(validators=[MinValueValidator(1)])
    price_at_sale = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        name = self.medicine_name or self.medicine.name
        return f"{self.quantity_sold} x {name} for {self.sale}"