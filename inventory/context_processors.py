from django.db.utils import OperationalError, ProgrammingError


def store_profile(request):
    from .models import StoreProfile

    try:
        profile = StoreProfile.objects.filter(pk=1).first()
    except (OperationalError, ProgrammingError):
        profile = None
    return {"store_profile": profile}