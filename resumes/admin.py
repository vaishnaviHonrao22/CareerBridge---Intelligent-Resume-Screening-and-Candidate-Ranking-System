from django.contrib import admin
from .models import Resume, Profile, JobPosting, Application


@admin.register(Resume)
class ResumeAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "email",
        "score",
        "is_shortlisted",
        "target_role",
        "uploaded_at",
    )
    list_filter = ("is_shortlisted", "target_role")
    search_fields = ("name", "email", "skills")


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "company_name", "phone")
    list_filter = ("role",)
    search_fields = ("user__username", "user__email", "company_name")


@admin.register(JobPosting)
class JobPostingAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "company",
        "recruiter",
        "status",
        "applicant_count",
        "created_at",
    )
    list_filter = ("status",)
    search_fields = ("title", "company", "required_skills")


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ("candidate", "job", "match_score", "status", "applied_at")
    list_filter = ("status",)
    search_fields = ("candidate__username", "job__title")
