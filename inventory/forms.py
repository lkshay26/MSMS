from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User, Group
from .models import Medicine, Supplier

# --- 1. Staff User Creation Form ---
class StaffUserCreationForm(UserCreationForm):
    # Optionally add fields here if you use a custom user model or want to set specific attributes 
    # For now, we will rely on the default fields (username, password, password confirmation)
    
    # We add a way to control the staff status/permissions
    is_staff = forms.BooleanField(label='Is Staff Member (Can access POS/Dashboard)', required=False)
    
    class Meta:
        model = User
        fields = ('username', 'is_staff') # Include is_staff to map to our custom field

    def save(self, commit=True):
        user = super().save(commit=False)
        user.is_staff = self.cleaned_data['is_staff']
        
        # Optionally set other permissions (e.g., is_superuser=False)
        user.is_superuser = False 
        
        if commit:
            user.save()
        return user


# --- 2. Medicine Form (Required for add_medicine view) ---
class MedicineForm(forms.ModelForm):
    # NOTE: Assuming Medicine model has the fields below.
    # This form is needed for the 'add_medicine' view to function correctly.
    class Meta:
        model = Medicine
        fields = ['name', 'generic_name', 'batch_no', 'description', 'unit_price', 'quantity', 'expiry_date', 'supplier']
        widgets = {
            'expiry_date': forms.DateInput(attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 3}),
        }