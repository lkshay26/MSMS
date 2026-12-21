from django.urls import path
from django.contrib import admin
from . import views

admin.site.site_header = "Medical Store Management System Admin"
admin.site.site_title = "Medical Store Management Portal"
admin.site.index_title = "Welcome to the MSMS Administrator Panel"

urlpatterns = [
    # Main dashboard view
    path('', views.inventory_dashboard, name='inventory_dashboard'),
    path('add/', views.add_medicine, name='add_medicine'),
    path('sale/', views.process_sale, name='process_sale'),
    path('sale/payment/', views.payment_page, name='payment_page'),
    path('sale/invoice/<str:invoice_number>/', views.sale_invoice, name='sale_invoice'),
    path('api/search_medicine/', views.search_medicine_api, name='search_medicine_api'),

    path('staff/add/', views.create_user, name='create_user'),
]