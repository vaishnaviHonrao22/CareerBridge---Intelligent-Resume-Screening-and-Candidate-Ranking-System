from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
import datetime


class Profile(models.Model):
    ROLE_CHOICES = [
        ("admin", "Admin"),
        ("recruiter", "Recruiter"),
        ("candidate", "Candidate"),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="candidate")
    phone = models.CharField(max_length=20, blank=True, default="")
    bio = models.TextField(blank=True, default="")
    company_name = models.CharField(max_length=200, blank=True, default="")

    # Dream Job Feature
    dream_role = models.CharField(max_length=200, blank=True, default="")
    dream_company = models.CharField(max_length=200, blank=True, default="")
    
    # Skills Feature
    skills = models.TextField(blank=True, default="", help_text="Comma-separated list of skills")

    # Streak Feature
    streak_count = models.IntegerField(default=0)
    last_login_date = models.DateField(null=True, blank=True)

    def __str__(self):
        return f"{self.user.username} — {self.role}"

    def update_streak(self):
        today = timezone.now().date()
        if self.last_login_date == today:
            return
        if self.last_login_date == today - datetime.timedelta(days=1):
            self.streak_count += 1
        else:
            self.streak_count = 1
        self.last_login_date = today
        self.save()


class Resume(models.Model):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="resumes", null=True, blank=True
    )
    name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=20, blank=True, default="")
    resume_file = models.FileField(upload_to="resumes/", blank=True, null=True)
    extracted_text = models.TextField(blank=True, default="")

    # Parsing Results
    skills = models.TextField(blank=True, default="")
    education = models.TextField(blank=True, default="")
    experience_years = models.FloatField(default=0.0)
    certifications_extracted = models.TextField(blank=True, default="")
    projects_extracted = models.TextField(blank=True, default="")

    score = models.FloatField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    is_shortlisted = models.BooleanField(default=False)
    target_role = models.CharField(max_length=200, blank=True, default="")
    recommended_skills = models.TextField(blank=True, default="")

    # ATS Feature
    ats_score = models.FloatField(default=0)
    ats_issues = models.TextField(blank=True, default="")
    ats_resume_html = models.TextField(blank=True, default="")
    ats_resume_pdf = models.FileField(upload_to="ats_resumes/", blank=True, null=True)

    def __str__(self):
        return f"{self.name} — {self.score}%"

    @property
    def skills_list(self):
        return [s.strip() for s in self.skills.split(",") if s.strip()]


class JobPosting(models.Model):
    STATUS_CHOICES = [("active", "Active"), ("closed", "Closed"), ("draft", "Draft")]
    recruiter = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="job_postings"
    )
    title = models.CharField(max_length=200)
    company = models.CharField(max_length=200)
    description = models.TextField()
    required_skills = models.TextField(
        help_text="Comma-separated list of required skills"
    )
    location = models.CharField(max_length=200, blank=True, default="Remote")
    experience_required = models.FloatField(default=0)
    education_required = models.CharField(
        max_length=200, blank=True, default="Bachelors"
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="active")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} at {self.company}"

    def applicant_count(self):
        return self.applications.count()

    @property
    def skills_list(self):
        return [s.strip() for s in self.required_skills.split(",") if s.strip()]


class Application(models.Model):
    STATUS_CHOICES = [
        ("applied", "Applied"),
        ("shortlisted", "Shortlisted"),
        ("hired", "Hired"),
        ("rejected", "Rejected"),
    ]
    candidate = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="applications"
    )
    job = models.ForeignKey(
        JobPosting, on_delete=models.CASCADE, related_name="applications"
    )
    resume = models.ForeignKey(
        Resume, on_delete=models.CASCADE, related_name="applications"
    )
    match_score = models.FloatField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="applied")
    applied_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("candidate", "job")
        ordering = ["-match_score"]

    def __str__(self):
        return f"{self.candidate.username} → {self.job.title} ({self.status})"


class Certification(models.Model):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="certifications"
    )
    title = models.CharField(max_length=200)
    issuing_org = models.CharField(max_length=200)
    issue_date = models.DateField()
    certificate_file = models.FileField(
        upload_to="certificates/", blank=True, null=True
    )


class Achievement(models.Model):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="achievements"
    )
    title = models.CharField(max_length=200)
    description = models.TextField()
    date = models.DateField()


class Competition(models.Model):
    title = models.CharField(max_length=200)
    organizer = models.CharField(max_length=200)
    description = models.TextField()
    link = models.URLField()
    deadline = models.DateField()
    category = models.CharField(max_length=100, default="Hackathon")
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="created_competitions")
    participants = models.ManyToManyField(User, related_name="joined_competitions", blank=True)

    def __str__(self):
        return self.title


class Course(models.Model):
    title = models.CharField(max_length=200)
    platform = models.CharField(max_length=100)
    link = models.URLField()
    related_skill = models.CharField(max_length=100)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="created_courses")
    students = models.ManyToManyField(User, related_name="enrolled_courses", blank=True)

    def __str__(self):
        return self.title


class Notification(models.Model):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="notifications"
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    link = models.CharField(max_length=500, null=True, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)


@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    if hasattr(instance, "profile"):
        instance.profile.save()
