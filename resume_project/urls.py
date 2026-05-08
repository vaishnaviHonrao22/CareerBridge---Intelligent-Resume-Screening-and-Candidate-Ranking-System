from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path("admin/", admin.site.urls),
    # 📦 APP ROUTES (includes login, logout, signup, profile, etc.)
    path("", include("resumes.urls")),
]

# 📁 MEDIA FILES (for resume uploads)
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
