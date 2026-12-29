from .i18n import current_lang
from .models import SiteSettings


def site(request):
    return {"company": SiteSettings.load(), "lang": current_lang()}
