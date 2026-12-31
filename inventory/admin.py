# inventory/admin.py
from django.contrib import admin
from .models import Medicine, Supplier, Sale, SaleItem, StoreProfile

# --- Customize Admin Display for Medicine ---
@admin.register(Medicine)
class MedicineAdmin(admin.ModelAdmin):
    # What fields to display in the list view
    list_display = ('name', 'batch_no', 'quantity', 'unit_price', 'expiry_date', 'supplier')
    
    # Fields to use for filtering in the sidebar
    list_filter = ('supplier', 'expiry_date')
    
    # Fields to search across
    search_fields = ('name', 'batch_no', 'generic_name')
    
    # Fields to edit directly in the list view
    list_editable = ('quantity', 'unit_price')

# --- Register other Models ---
@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ('name', 'phone', 'email')
    search_fields = ('name', 'phone')

# The SaleItem model needs to be displayed alongside the main Sale
class SaleItemInline(admin.TabularInline):
    model = SaleItem
    extra = 0 # Don't show extra empty forms

@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = ('invoice_number', 'sale_date', 'cashier', 'payment_method', 'total_amount', 'amount_paid', 'change_due')
    search_fields = ('invoice_number', 'cashier__username')
    list_filter = ('payment_method', 'sale_date', 'cashier')
    readonly_fields = ('invoice_number', 'idempotency_key', 'sale_date', 'cashier', 'payment_method', 'total_amount', 'amount_paid', 'change_due')
    inlines = [SaleItemInline]

    def has_delete_permission(self, request, obj=None):
        return False
    

@admin.register(StoreProfile)
class StoreProfileAdmin(admin.ModelAdmin):
    list_display = ("store_name", "contact_number", "gst_number", "updated_at")
    fieldsets = (
        (
            "Store Information",
            {"fields": ("store_name", "address", "contact_number")},
        ),
        (
            "Tax Details (Optional)",
            {"fields": ("gst_number",)},
        ),
    )

    def has_module_permission(self, request):
        return bool(request.user.is_active and request.user.is_superuser)

    def has_view_permission(self, request, obj=None):
        return bool(request.user.is_active and request.user.is_superuser)

    def has_change_permission(self, request, obj=None):
        return bool(request.user.is_active and request.user.is_superuser)

    def has_add_permission(self, request):
        if not (request.user.is_active and request.user.is_superuser):
            return False
        return not StoreProfile.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False