from django.shortcuts import render, redirect, get_object_or_404
from django.db.models import Avg
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.contrib.auth.decorators import login_required
from django.contrib.auth import authenticate, login, logout as auth_logout
from django.contrib.auth.models import User
from django.contrib import messages
from django.utils import timezone
from django.template.loader import get_template
from .models import (
    Resume,
    Profile,
    JobPosting,
    Application,
    Notification,
    Course,
    Competition,
)
from .decorators import recruiter_only, candidate_only, admin_only
from .utils import (
    extract_experience_years,
    get_skill_recommendations,
    generate_ats_context,
)
from xhtml2pdf import pisa
import io

JOB_DESCRIPTION = "Looking for a Python Django developer with skills in APIs, Machine Learning, and SQL"


# =========================
# 🔐 ROLE DECORATORS (REMOVED DUPLICATES)
# 📊 ADMIN DASHBOARD
# =========================
@login_required
@admin_only
def admin_dashboard(request):
    resumes = Resume.objects.all().order_by("-uploaded_at")

    total_resumes = resumes.count()
    shortlisted_count = resumes.filter(is_shortlisted=True).count()
    avg_score = resumes.aggregate(Avg("score"))["score__avg"] or 0

    top_candidate = resumes.order_by("-score").first()
    recent_resumes = resumes[:5]

    total_jobs = JobPosting.objects.count()
    total_applications = Application.objects.count()
    recent_applications = Application.objects.select_related(
        "job", "candidate", "resume"
    ).order_by("-applied_at")[:10]

    total_candidates = Profile.objects.filter(role="candidate").count()
    total_recruiters = Profile.objects.filter(role="recruiter").count()
    
    # Advanced stats
    total_hired = Application.objects.filter(status="hired").count()
    total_rejected = Application.objects.filter(status="rejected").count()
    total_pending = Application.objects.filter(status="applied").count()
    
    total_hackathons = Competition.objects.count()
    total_courses = Course.objects.count()
    
    # Data for charts
    import json
    chart_data = {
        'roles': json.dumps([total_candidates, total_recruiters]),
        'applications': json.dumps([total_pending, shortlisted_count, total_hired, total_rejected]),
        'activity': json.dumps([total_resumes, total_jobs, total_hackathons, total_courses])
    }

    # Score distribution buckets
    high_match = resumes.filter(score__gte=80).count()
    good_match = resumes.filter(score__gte=60, score__lt=80).count()
    avg_match = resumes.filter(score__gte=40, score__lt=60).count()
    low_match = resumes.filter(score__lt=40).count()

    # Top skills frequency
    from collections import Counter

    skill_counter = Counter()
    for r in resumes:
        if r.skills:
            for s in r.skills.split(","):
                s = s.strip()
                if s:
                    skill_counter[s.title()] += 1
    top_skills = skill_counter.most_common(6)

    # All Content for management
    all_jobs = JobPosting.objects.select_related("recruiter").order_by("-created_at")
    all_applications = Application.objects.select_related(
        "job", "candidate", "resume"
    ).order_by("-applied_at")
    
    # All Users for management
    all_users = User.objects.filter(is_superuser=False).select_related("profile").order_by("-date_joined")

    return render(
        request,
        "admin_dashboard.html",
        {
            "total_resumes": total_resumes,
            "shortlisted_count": shortlisted_count,
            "avg_score": round(avg_score, 2),
            "top_candidate": top_candidate,
            "recent_resumes": recent_resumes,
            "total_jobs": total_jobs,
            "total_applications": total_applications,
            "recent_applications": recent_applications,
            "total_candidates": total_candidates,
            "total_recruiters": total_recruiters,
            "total_hired": total_hired,
            "total_rejected": total_rejected,
            "total_pending": total_pending,
            "total_hackathons": total_hackathons,
            "total_courses": total_courses,
            "chart_data": chart_data,
            "high_match": high_match,
            "good_match": good_match,
            "avg_match": avg_match,
            "low_match": low_match,
            "top_skills": top_skills,
            "all_jobs": all_jobs,
            "all_applications": all_applications,
            "all_users": all_users,
        },
    )


@login_required
@admin_only
def admin_user_activity(request, user_id):
    managed_user = get_object_or_404(User, id=user_id)
    profile = getattr(managed_user, 'profile', None)
    
    # Activity data
    resumes = Resume.objects.filter(user=managed_user).order_by("-uploaded_at")
    applications = Application.objects.filter(candidate=managed_user).select_related("job").order_by("-applied_at")
    job_postings = JobPosting.objects.filter(recruiter=managed_user).order_by("-created_at")
    created_competitions = Competition.objects.filter(created_by=managed_user)
    created_courses = Course.objects.filter(created_by=managed_user)

    return render(request, "admin_user_activity.html", {
        "managed_user": managed_user,
        "profile": profile,
        "resumes": resumes,
        "applications": applications,
        "job_postings": job_postings,
        "created_competitions": created_competitions,
        "created_courses": created_courses,
    })


@login_required
@admin_only
def admin_delete_user(request, user_id):
    user_to_delete = get_object_or_404(User, id=user_id)
    if not user_to_delete.is_superuser:
        username = user_to_delete.username
        user_to_delete.delete()
        messages.success(request, f"User account '{username}' has been permanently removed.")
    else:
        messages.error(request, "Cannot delete a superuser.")
    return redirect("admin_dashboard")


@login_required
@admin_only
def admin_delete_job(request, job_id):
    job = get_object_or_404(JobPosting, id=job_id)
    recruiter = job.recruiter
    job_title = job.title
    
    # Notify recruiter before deletion
    Notification.objects.create(
        user=recruiter,
        title="Job Posting Removed",
        message=f"Your job posting for '{job_title}' has been removed by the administrator.",
        link="#"
    )
    
    job.delete()
    messages.success(request, f"Job posting '{job_title}' removed and recruiter notified.")
    return redirect("admin_dashboard")


@login_required
@admin_only
def admin_delete_application(request, app_id):
    app = get_object_or_404(Application, id=app_id)
    candidate = app.candidate
    job_title = app.job.title
    
    # Notify candidate
    Notification.objects.create(
        user=candidate,
        title="Application Cancelled",
        message=f"Your application for '{job_title}' has been cancelled by the administrator.",
        link="/my-applications/"
    )
    
    app.delete()
    messages.success(request, f"Application for '{job_title}' removed and candidate notified.")
    return redirect("admin_dashboard")


@login_required
@admin_only
def admin_delete_resume(request, resume_id):
    resume = get_object_or_404(Resume, id=resume_id)
    user = resume.user
    resume_name = resume.name
    
    if user:
        # Notify user
        Notification.objects.create(
            user=user,
            title="Resume Document Removed",
            message=f"Your resume document '{resume_name}' has been removed from the platform by the administrator.",
            link="/history/"
        )
    
    resume.delete()
    messages.success(request, f"Resume '{resume_name}' removed.")
    return redirect("admin_dashboard")


# =========================
# 📤 UPLOAD RESUME
# =========================
@login_required
def upload_resume(request):
    if request.method == "POST":
        target_role = request.POST.get("target_role", "")
        file = request.FILES.get("resume")

        if not file:
            messages.error(request, "Please select a file to upload.")
            return render(request, "upload.html")

        if not file.name.endswith((".pdf", ".docx")):
            messages.error(request, "Only PDF or DOCX files are allowed")
            return render(request, "upload.html")

        resume = Resume.objects.create(
            user=request.user,
            name="Unparsed",
            email="unparsed@example.com",
            resume_file=file,
            target_role=target_role,
        )

        try:
            from .utils import parse_resume_with_api
            api_data = parse_resume_with_api(resume.resume_file.path)

            if not api_data or not api_data.get("name") or not api_data.get("email"):
                resume.delete()
                messages.error(request, "Could not extract contact details. Please upload a professional resume.")
                return render(request, "upload.html")

            resume.name = api_data.get("name")
            resume.email = api_data.get("email")
            resume.phone = api_data.get("phone", "")
            
            skills = api_data.get("skills", [])
            if isinstance(skills, str):
                skills = [s.strip() for s in skills.split(",")]
            resume.skills = ", ".join(skills)
            
            resume.education = api_data.get("education", "")
            raw_text = api_data.get("raw_text", "")
            resume.extracted_text = raw_text
            resume.experience_years = extract_experience_years(raw_text)

            # Calculate Specific ATS Score
            from .utils import calculate_ats_score_and_issues
            ats_score, ats_issues = calculate_ats_score_and_issues(resume)
            resume.ats_score = ats_score
            resume.ats_issues = "|".join(ats_issues)
            resume.score = ats_score # Sync main score
            resume.save()

            messages.success(request, "Resume analysis complete!")
            return redirect("resume_report", resume_id=resume.id)

        except Exception as e:
            messages.error(request, f"Error processing resume: {str(e)}")
            return redirect("history")

    return render(request, "upload.html")


@login_required
def api_upload_resume(request):
    if request.method == "POST":
        file = request.FILES.get("resume")
        if not file:
            return JsonResponse({"error": "No file uploaded"}, status=400)

        resume = Resume.objects.create(
            user=request.user,
            name="Unparsed",
            email="unparsed@example.com",
            resume_file=file
        )

        try:
            from .utils import parse_resume_with_api, calculate_ats_score_and_issues, extract_experience_years
            api_data = parse_resume_with_api(resume.resume_file.path)
            
            if api_data:
                resume.name = api_data.get("name", "User")
                resume.email = api_data.get("email", "")
                resume.extracted_text = api_data.get("raw_text", "")
                resume.experience_years = extract_experience_years(resume.extracted_text)
                
                ats_score, ats_issues = calculate_ats_score_and_issues(resume)
                resume.ats_score = ats_score
                resume.score = ats_score
                resume.save()

                return JsonResponse({
                    "success": True, 
                    "resume_id": resume.id, 
                    "name": resume.name,
                    "message": f"Successfully uploaded and analyzed {resume.name}'s resume."
                })
            else:
                return JsonResponse({"error": "Failed to parse resume content."}, status=400)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)

    return JsonResponse({"error": "POST request required"}, status=405)


@login_required
def resume_report(request, resume_id):
    resume = get_object_or_404(Resume, id=resume_id)
    
    # Check permissions: owner OR recruiter OR admin
    is_authorized = False
    if resume.user == request.user:
        is_authorized = True
    elif hasattr(request.user, 'profile') and request.user.profile.role in ['recruiter', 'admin']:
        is_authorized = True
        
    if not is_authorized:
         return HttpResponseForbidden("You do not have permission to view this report.")
         
    issues = resume.ats_issues.split("|") if resume.ats_issues else []
    
    profile = resume.user.profile if resume.user and hasattr(resume.user, 'profile') else None
    profile_skills = [s.strip() for s in profile.skills.split(",")] if profile and profile.skills else []
    
    # Check for specific job application context
    app_id = request.GET.get('app_id')
    application_context = None
    role_match_analysis = None
    
    if app_id and hasattr(request.user, 'profile') and request.user.profile.role in ['recruiter', 'admin']:
        from .models import Application
        application = Application.objects.filter(id=app_id, resume=resume).first()
        if application:
            application_context = application
            
            # Generate AI Analysis for this specific role
            from .utils import _call_ai
            prompt = f"""
            As an expert technical recruiter, briefly analyze how well this candidate fits the role.
            Job Role: {application.job.title}
            Required Skills: {application.job.required_skills}
            
            Candidate Skills: {resume.skills}
            Match Score: {application.match_score}%
            
            Provide a 3-sentence summary highlighting their strongest overlapping skills and any critical gaps. Be objective. Do not use markdown headers, just plain text or bolding.
            """
            role_match_analysis = _call_ai(prompt) or "AI analysis currently unavailable."

    # Calculate match for ALL active jobs if viewed by a recruiter
    job_matches = []
    if hasattr(request.user, 'profile') and request.user.profile.role == 'recruiter':
        from .models import JobPosting
        active_jobs = JobPosting.objects.filter(recruiter=request.user, status="active").order_by('-created_at')
        
        candidate_skills_set = set([s.lower().strip() for s in resume.skills_list if s.strip()])
        if profile and profile.skills:
            candidate_skills_set.update([s.lower().strip() for s in profile.skills.split(",") if s.strip()])
            
        for job in active_jobs:
            job_skills_set = set([s.lower().strip() for s in job.skills_list if s.strip()])
            if not job_skills_set:
                continue
                
            missing_skills = job_skills_set - candidate_skills_set
            
            # Simple weight calculation based on overlap
            overlap = len(job_skills_set) - len(missing_skills)
            score = (overlap / len(job_skills_set)) * 100 if len(job_skills_set) > 0 else 0
            
            job_matches.append({
                "job": job,
                "score": int(score),
                "missing_skills": list(missing_skills)[:5], # Show up to 5 missing skills
                "is_applied": application_context and application_context.job.id == job.id
            })
            
        # Sort by score descending
        job_matches.sort(key=lambda x: x['score'], reverse=True)

    return render(request, "resume_report.html", {
        "resume": resume,
        "profile": profile,
        "profile_skills": profile_skills,
        "score": resume.ats_score,
        "issues": issues,
        "is_low_score": resume.ats_score < 75,
        "application_context": application_context,
        "role_match_analysis": role_match_analysis,
        "job_matches": job_matches
    })


# =========================
# 📊 RESULTS PAGE
# =========================
@login_required
def results(request):
    resumes = Resume.objects.all().order_by("-score")

    skill = request.GET.get("skill")
    if skill:
        resumes = resumes.filter(skills__icontains=skill)

    top_candidate = resumes.first()

    return render(
        request, "results.html", {"resumes": resumes, "top_candidate": top_candidate}
    )


# =========================
# ⭐ SHORTLIST TOGGLE
# =========================
@login_required
def toggle_shortlist(request, id):
    resume = get_object_or_404(Resume, id=id)
    resume.is_shortlisted = not resume.is_shortlisted
    resume.save()
    return redirect("results")


# =========================
# ⭐ SHORTLIST PAGE
# =========================
@login_required
def shortlisted(request):
    user_role = getattr(request.user.profile, 'role', 'candidate') if hasattr(request.user, 'profile') else 'candidate'
    
    if user_role == 'recruiter':
        # Show resumes shortlisted by this recruiter (or globally for now)
        resumes = Resume.objects.filter(is_shortlisted=True)
        return render(request, "shortlisted.html", {"resumes": resumes})
    else:
        # Show candidate's shortlisted applications
        shortlisted_apps = Application.objects.filter(candidate=request.user, status="shortlisted")
        return render(request, "my_applications.html", {"applications": shortlisted_apps, "title": "My Shortlisted Applications"})


# =========================
# 📁 HISTORY PAGE
# =========================
@login_required
def history(request):
    resumes = Resume.objects.filter(user=request.user).order_by("-uploaded_at")
    return render(request, "history.html", {"resumes": resumes})


# =========================
# 📝 MY APPLICATIONS PAGE
# =========================
@login_required
def my_applications(request):
    apps = Application.objects.filter(candidate=request.user).order_by("-applied_at")
    return render(request, "my_applications.html", {"applications": apps, "title": "All My Applications"})


# =========================
# 📥 DOWNLOAD REPORT
# =========================
@login_required
def download_report(request, id):
    resume = get_object_or_404(Resume, id=id)

    content = f"""
Resume Report
─────────────────────────────

Name: {resume.name}
Email: {resume.email}

Score: {resume.score}%
Skills: {resume.skills}
Missing: {resume.recommended_skills}

Generated by AI Resume Screener
"""

    response = HttpResponse(content, content_type="text/plain")
    response["Content-Disposition"] = f"attachment; filename=report_{resume.name}.txt"

    return response


# =========================
# 📝 SIGNUP
# =========================
def signup(request):
    if request.method == "POST":
        first_name = request.POST.get("first_name", "").strip()
        last_name = request.POST.get("last_name", "").strip()
        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        confirm_password = request.POST.get("confirm_password", "")
        role = request.POST.get("role", "candidate")
        company_name = request.POST.get("company_name", "").strip()

        # Validation
        if not username or not password:
            messages.error(request, "Username and password are required.")
            return render(request, "signup.html")

        if password != confirm_password:
            messages.error(request, "Passwords do not match.")
            return render(request, "signup.html")

        if len(password) < 6:
            messages.error(request, "Password must be at least 6 characters.")
            return render(request, "signup.html")

        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already taken.")
            return render(request, "signup.html")

        if email and User.objects.filter(email=email).exists():
            messages.error(request, "Email already registered.")
            return render(request, "signup.html")

        if role == "recruiter" and not company_name:
            messages.error(request, "Company name is required for recruiters.")
            return render(request, "signup.html")

        user = User.objects.create_user(
            username=username,
            password=password,
            email=email,
            first_name=first_name,
            last_name=last_name,
        )

        # Profile is auto-created via signal, now update it
        user.profile.role = role
        if role == "recruiter":
            user.profile.company_name = company_name
        user.profile.save()

        messages.success(request, "Account created successfully! Please login.")
        return redirect("login")

    return render(request, "signup.html")


# =========================
# 🔐 LOGIN
# =========================
def custom_login(request):
    if request.user.is_authenticated:
        return redirect("results")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)

            # ✅ ROLE BASED REDIRECT
            if hasattr(user, "profile"):
                if user.profile.role == "admin":
                    return redirect("admin_dashboard")
                elif user.profile.role == "recruiter":
                    return redirect("recruiter_dashboard")
                elif user.profile.role == "candidate":
                    return redirect("candidate_dashboard")

            if user.is_superuser:
                return redirect("admin_dashboard")

            # fallback
            return redirect("candidate_dashboard")

        else:
            messages.error(request, "Invalid username or password.")
            return render(request, "login.html")

    return render(request, "login.html")


# =========================
# 🚪 LOGOUT
# =========================
def custom_logout(request):
    auth_logout(request)
    messages.success(request, "You have been logged out.")
    return redirect("login")


# =========================
# 👤 USER PROFILE
# =========================
@login_required
def profile(request):
    user = request.user

    # Ensure profile exists
    if not hasattr(user, "profile"):
        Profile.objects.create(user=user)

    if request.method == "POST":
        user.first_name = request.POST.get("first_name", "").strip()
        user.last_name = request.POST.get("last_name", "").strip()
        user.email = request.POST.get("email", "").strip()
        user.save()

        user.profile.phone = request.POST.get("phone", "").strip()
        user.profile.bio = request.POST.get("bio", "").strip()
        user.profile.dream_role = request.POST.get("dream_role", "").strip()
        user.profile.dream_company = request.POST.get("dream_company", "").strip()
        user.profile.skills = request.POST.get("skills", "").strip()
        user.profile.save()

        messages.success(request, "Profile updated successfully!")
        return redirect("profile")

    return render(
        request,
        "profile.html",
        {
            "profile_user": user,
        },
    )


# =========================
# 🎓 CANDIDATE DASHBOARD
# =========================
@login_required
@candidate_only
def candidate_dashboard(request):
    user = request.user
    resume = Resume.objects.filter(user=user).order_by("-uploaded_at").first()

    # Stats
    total_resumes = Resume.objects.filter(user=user).count()
    applications = Application.objects.filter(candidate=user).select_related("job")
    total_applications = applications.count()
    shortlisted_count = applications.filter(status="shortlisted").count()
    avg_score = (
        Resume.objects.filter(user=user).aggregate(Avg("score"))["score__avg"] or 0
    )

    return render(
        request,
        "candidate_dashboard.html",
        {
            "resume": resume,
            "total_resumes": total_resumes,
            "total_applications": total_applications,
            "shortlisted_count": shortlisted_count,
            "avg_score": round(avg_score, 1),
            "applications": applications,
            "latest_jobs": JobPosting.objects.filter(status="active").order_by("-created_at")[:3],
            "latest_hacks": Competition.objects.filter(deadline__gte=timezone.now().date()).order_by("-id")[:2],
            "latest_courses": Course.objects.all().order_by("-id")[:2],
        },
    )


@login_required
@candidate_only
def profile_strength(request):
    user = request.user
    profile = user.profile
    resume = Resume.objects.filter(user=user).order_by("-uploaded_at").first()

    completeness = 0
    if user.first_name:
        completeness += 10
    if user.last_name:
        completeness += 10
    if user.email:
        completeness += 10
    if profile.phone:
        completeness += 10
    if profile.bio:
        completeness += 10
    if profile.dream_role:
        completeness += 10
    if resume:
        completeness += 40

    strength = "Weak"
    if resume:
        if resume.score >= 80:
            strength = "Strong"
        elif resume.score >= 50:
            strength = "Average"

    return render(
        request,
        "profile_strength.html",
        {"completeness": completeness, "strength": strength},
    )


@login_required
@candidate_only
def dream_job_journey(request):
    user = request.user
    profile = user.profile
    resume = Resume.objects.filter(user=user).order_by("-uploaded_at").first()
    gap_skills = []
    if profile.dream_role and resume:
        rec_data = get_skill_recommendations(resume.skills_list, profile.dream_role)
        gap_skills = rec_data["recommendations"]
    return render(
        request,
        "dream_job_journey.html",
        {"profile": profile, "gap_skills": gap_skills, "resume": resume},
    )


@login_required
@candidate_only
def recommended_jobs_view(request):
    user = request.user
    profile = getattr(user, 'profile', None)
    if not profile:
        return redirect('candidate_dashboard')
    
    # Use skills ONLY from manually entered Profile
    user_skills_raw = profile.skills
    recommended_jobs = []
    
    if user_skills_raw:
        user_skills = [s.strip().lower() for s in user_skills_raw.split(",") if s.strip()]
        all_active_jobs = JobPosting.objects.filter(status="active")
        
        for job in all_active_jobs:
            job_skills = [s.strip().lower() for s in job.required_skills.split(",") if s.strip()]
            common_skills = set(user_skills) & set(job_skills)
            
            if common_skills:
                match_percent = (len(common_skills) / len(job_skills)) * 100 if job_skills else 0
                if match_percent >= 1:
                    job.match_percent = int(match_percent)
                    recommended_jobs.append(job)
        
        recommended_jobs.sort(key=lambda x: x.match_percent, reverse=True)
        recommended_jobs = recommended_jobs[:9]

    applied_job_ids = Application.objects.filter(candidate=user).values_list("job_id", flat=True)
    
    return render(
        request, "recommended_jobs.html", {
            "recommended_jobs": recommended_jobs,
            "applied_job_ids": applied_job_ids,
            "has_profile_skills": bool(user_skills_raw)
        }
    )


@login_required
def bridge_the_gap(request):
    user = request.user
    user_role = getattr(user.profile, 'role', 'candidate') if hasattr(user, 'profile') else 'candidate'
    
    if user_role == 'recruiter':
        relevant_courses = Course.objects.filter(created_by=user).order_by("-id")
        return render(request, "bridge_the_gap.html", {"relevant_courses": relevant_courses, "is_recruiter": True})
    
    resume = Resume.objects.filter(user=user).order_by("-uploaded_at").first()
    relevant_courses = []
    profile = getattr(user, 'profile', None)
    if profile and profile.dream_role and resume:
        rec_data = get_skill_recommendations(resume.skills_list, profile.dream_role)
        gap_skills = rec_data["recommendations"]
        if gap_skills:
            relevant_courses = Course.objects.filter(related_skill__in=gap_skills)[:10]
    
    # Fallback to general courses if nothing specific found
    if not relevant_courses:
        relevant_courses = Course.objects.all().order_by('-id')[:10]
    
    # Also show enrolled courses
    enrolled_courses = user.enrolled_courses.all()
    
    return render(
        request, "bridge_the_gap.html", {
            "relevant_courses": relevant_courses,
            "enrolled_courses": enrolled_courses
        }
    )


@login_required
def hackathons_view(request):
    if hasattr(request.user, 'profile') and request.user.profile.role == 'recruiter':
        hackathons = Competition.objects.filter(created_by=request.user).order_by("deadline")
        return render(request, "hackathons.html", {"hackathons": hackathons, "is_recruiter": True})
        
    hackathons = Competition.objects.filter(
        deadline__gte=timezone.now().date()
    ).order_by("deadline")
    
    joined_hacks = request.user.joined_competitions.all()
    
    return render(request, "hackathons.html", {
        "hackathons": hackathons,
        "joined_hacks": joined_hacks
    })


@login_required
@candidate_only
def available_jobs(request):
    user = request.user
    
    # Handle New Upload specifically for matching (No redirect to ATS report)
    if request.method == "POST" and request.FILES.get("resume"):
        file = request.FILES.get("resume")
        resume = Resume.objects.create(
            user=user,
            name=user.username,
            email=user.email,
            resume_file=file
        )
        try:
            from .utils import parse_resume_with_api
            api_data = parse_resume_with_api(resume.resume_file.path)
            if api_data:
                skills = api_data.get("skills", [])
                if isinstance(skills, list):
                    skills = ", ".join(skills)
                resume.skills = skills
                resume.extracted_text = api_data.get("raw_text", "")
                resume.save()
            messages.success(request, "Resume scanned! Here are your matches.")
        except Exception as e:
            messages.error(request, f"Matching Error: {str(e)}")
        
        return redirect("available_jobs")

    resume = Resume.objects.filter(user=user).order_by("-uploaded_at").first()
    
    resume_based_jobs = []
    has_resume = False
    
    if resume and resume.skills:
        has_resume = True
        user_skills = [s.strip().lower() for s in resume.skills.split(",") if s.strip()]
        all_active_jobs = JobPosting.objects.filter(status="active")
        
        for job in all_active_jobs:
            job_skills = [s.strip().lower() for s in job.required_skills.split(",") if s.strip()]
            common_skills = set(user_skills) & set(job_skills)
            
            if common_skills:
                match_percent = (len(common_skills) / len(job_skills)) * 100 if job_skills else 0
                if match_percent >= 1:
                    job.match_percent = int(match_percent)
                    resume_based_jobs.append(job)
        
        resume_based_jobs.sort(key=lambda x: x.match_percent, reverse=True)
    
    applied_job_ids = Application.objects.filter(candidate=user).values_list("job_id", flat=True)
    
    return render(
        request, "available_jobs.html", {
            "jobs": resume_based_jobs,
            "applied_job_ids": applied_job_ids,
            "has_resume": has_resume
        }
    )


@login_required
@candidate_only
def streaks_view(request):
    user = request.user
    profile = user.profile
    profile.update_streak()
    return render(request, "streaks.html", {"streak": profile.streak_count})


@login_required
@candidate_only
def ats_resume_builder(request):
    user = request.user
    resume = Resume.objects.filter(user=user).order_by("-uploaded_at").first()

    if not resume:
        messages.warning(request, "Please upload a resume first.")
        return redirect("candidate_dashboard")

    # Get template type from GET params (default to professional)
    template_type = request.GET.get("type", "professional")
    template_map = {
        "professional": "ats_resume_professional.html",
        "skills": "ats_resume_skills.html",
        "experience": "ats_resume_experience.html",
    }
    template_name = template_map.get(template_type, "ats_resume_professional.html")

    context = generate_ats_context(resume)

    if request.GET.get("download") == "true":
        template = get_template(template_name)
        html = template.render(context)
        result = io.BytesIO()
        pdf = pisa.pisaDocument(io.BytesIO(html.encode("UTF-8")), result)
        if not pdf.err:
            response = HttpResponse(result.getvalue(), content_type="application/pdf")
            response["Content-Disposition"] = (
                f'attachment; filename="ATS_{template_type.title()}_Resume_{user.username}.pdf"'
            )
            return response
        return HttpResponse("Error generating PDF")

    # Parse issues list
    issues = resume.ats_issues.split("|") if resume.ats_issues else []

    return render(
        request,
        "ats_resume_builder.html",
        {
            "ats_context": context,
            "resume": resume,
            "old_score": resume.ats_score,
            "new_score": 95,
            "issues": issues,
            "current_type": template_type,
            "template_name": template_name,
        },
    )


# =========================
# 🏢 RECRUITER DASHBOARD
# =========================
@login_required
@recruiter_only
def recruiter_dashboard(request):
    jobs = JobPosting.objects.filter(recruiter=request.user, status="active").order_by("-created_at")

    if request.method == "POST":
        title = request.POST.get("title")
        description = request.POST.get("description")
        required_skills = request.POST.get("required_skills")

        JobPosting.objects.create(
            recruiter=request.user,
            company=request.user.profile.company_name,
            title=title,
            description=description,
            required_skills=required_skills,
        )
        
        # Notify candidates
        notify_all_candidates(
            f"New Job Opportunity: {title}",
            f"{request.user.profile.company_name} is looking for a {title}. Check it out now!",
            link="/available-jobs/"
        )
        
        messages.success(request, "Job posting created successfully!")
        return redirect("recruiter_dashboard")

    from .models import Application

    total_jobs = jobs.count()
    my_applications = Application.objects.filter(
        job__recruiter=request.user
    ).select_related("job", "candidate", "resume")
    total_applicants = my_applications.count()
    shortlisted_count = my_applications.filter(status="shortlisted").count()
    hired_count = my_applications.filter(status="hired").count()

    # Average match score
    avg_match = my_applications.aggregate(Avg("match_score"))["match_score__avg"] or 0

    # Score distribution
    high_match = my_applications.filter(match_score__gte=80).count()
    good_match = my_applications.filter(match_score__gte=60, match_score__lt=80).count()
    avg_match_count = my_applications.filter(
        match_score__gte=40, match_score__lt=60
    ).count()
    low_match = my_applications.filter(match_score__lt=40).count()

    # Top skills from applicant resumes
    from collections import Counter

    skill_counter = Counter()
    for app in my_applications:
        if app.resume and app.resume.skills:
            for s in app.resume.skills.split(","):
                s = s.strip()
                if s:
                    skill_counter[s.title()] += 1
    top_skills = skill_counter.most_common(5)

    # Recent applications
    recent_applications = my_applications.order_by("-applied_at")[:5]

    return render(
        request,
        "recruiter_dashboard.html",
        {
            "jobs": jobs,
            "total_jobs": total_jobs,
            "total_applicants": total_applicants,
            "shortlisted_count": shortlisted_count,
            "hired_count": hired_count,
            "avg_match": round(avg_match, 1),
            "high_match": high_match,
            "good_match": good_match,
            "avg_match_count": avg_match_count,
            "low_match": low_match,
            "top_skills": top_skills,
            "recent_applications": recent_applications,
        },
    )


# =========================
# 💼 MANAGE JOBS PAGE (RECRUITER)
# =========================
@login_required
@recruiter_only
def manage_jobs(request):
    jobs = JobPosting.objects.filter(recruiter=request.user, status="active").order_by("-created_at")
    return render(request, "manage_jobs.html", {"jobs": jobs})


# =========================
# 💼 JOB DETAILS PAGE (CANDIDATE)
# =========================
@login_required
@candidate_only
def job_details(request, job_id):
    job = get_object_or_404(JobPosting, id=job_id)
    has_applied = Application.objects.filter(candidate=request.user, job=job).exists()
    
    resume = Resume.objects.filter(user=request.user).order_by("-uploaded_at").first()
    preview_score = 0
    missing_skills = []
    
    if resume:
        found_skills = [s.strip().lower() for s in resume.skills.split(",")]
        req_skills = [s.strip().lower() for s in job.required_skills.split(",") if s.strip()]
        missing_skills = [s.strip() for s in job.required_skills.split(",") if s.strip().lower() not in found_skills]
        
        if req_skills:
            matched = len(req_skills) - len(missing_skills)
            preview_score = (matched / len(req_skills)) * 100

    # Notify recruiter that their post was viewed
    if job.recruiter and job.recruiter != request.user:
        Notification.objects.create(
            user=job.recruiter,
            title="Job Post Viewed",
            message=f"Candidate '{request.user.username}' viewed your job post for '{job.title}'.",
            link="/recruiter/" # Or a specific job stats link if available
        )

    return render(request, "job_details.html", {
        "job": job,
        "has_applied": has_applied,
        "preview_score": round(preview_score, 0),
        "missing_skills": missing_skills,
        "has_resume": resume is not None
    })


# =========================
# 📝 APPLY FOR JOB
# =========================
@login_required
@candidate_only
def apply_job(request, job_id):
    job = get_object_or_404(JobPosting, id=job_id)
    resume = Resume.objects.filter(user=request.user).order_by("-uploaded_at").first()

    if not resume:
        messages.error(request, "Please upload a resume first before applying.")
        return redirect("candidate_dashboard")

    if Application.objects.filter(candidate=request.user, job=job).exists():
        messages.warning(request, "You have already applied for this job.")
        return redirect("candidate_dashboard")

    # Calculate match score based on job requirements
    found_skills = [s.strip().lower() for s in resume.skills.split(",")]
    req_skills = [
        s.strip().lower() for s in job.required_skills.split(",") if s.strip()
    ]
    missing = [s for s in req_skills if s not in found_skills]

    req_skills = [s.strip() for s in job.required_skills.split(",") if s.strip()]
    score = 0
    if req_skills:
        matched = len(req_skills) - len(missing)
        score = (matched / len(req_skills)) * 100

    Application.objects.create(
        candidate=request.user, job=job, resume=resume, match_score=score
    )

    # Notify recruiter
    if job.recruiter:
        Notification.objects.create(
            user=job.recruiter,
            title="New Job Application",
            message=f"Candidate '{request.user.username}' has applied for '{job.title}'.",
            link="/recruiter/"
        )

    messages.success(request, f"Successfully applied to {job.title} at {job.company}!")
    return redirect("candidate_dashboard")


# =========================
# 🔄 UPDATE APPLICATION STATUS (RECRUITER)
# =========================
@login_required
@recruiter_only
def update_application_status(request, app_id, status):
    application = get_object_or_404(Application, id=app_id)
    # Ensure this recruiter owns the job
    if application.job.recruiter != request.user:
        return HttpResponseForbidden(
            "You do not have permission to modify this application."
        )

    valid_statuses = ["applied", "shortlisted", "hired", "rejected"]
    if status in valid_statuses:
        application.status = status
        application.save()
        messages.success(
            request, f"Application status updated to {status.capitalize()}."
        )
    else:
        messages.error(request, "Invalid status provided.")

    return redirect("recruiter_dashboard")


# =========================
# 🔴/🟢 TOGGLE JOB STATUS
# =========================
@login_required
@recruiter_only
def toggle_job_status(request, job_id):
    job = get_object_or_404(JobPosting, id=job_id)
    if job.recruiter != request.user:
        return HttpResponseForbidden("You do not have permission to modify this job.")

    job.status = "closed" if job.status == "active" else "active"
    job.save()
    messages.success(request, f"Job '{job.title}' is now {job.status}.")
    return redirect("recruiter_dashboard")

@login_required
@recruiter_only
def recruiter_job_history(request):
    jobs = JobPosting.objects.filter(recruiter=request.user, status="closed").order_by("-created_at")
    return render(request, "recruiter_job_history.html", {"jobs": jobs})


# =========================
# 🎙️ MOCK INTERVIEW VIEWS
# =========================
@login_required
@candidate_only
def mock_interview(request, resume_id):
    resume = get_object_or_404(Resume, id=resume_id, user=request.user)
    return render(request, "mock_interview.html", {"resume": resume})


@login_required
def interview_chat_api(request):
    if request.method == "POST":
        import json
        data = json.loads(request.body)
        user_message = data.get("message")
        resume_id = data.get("resume_id")
        chat_history = data.get("history", [])

        resume = get_object_or_404(Resume, id=resume_id)
        
        # Check permission (optional, but good for security)
        if resume.user != request.user and not request.user.is_staff:
             return JsonResponse({"error": "Unauthorized"}, status=403)

        from .utils import ai_generate_interview_chat
        response_text = ai_generate_interview_chat(resume.extracted_text, user_message, chat_history)
        
        return JsonResponse({"response": response_text})

    return JsonResponse({"error": "Invalid request"}, status=400)


@login_required
@candidate_only
def start_interview(request):
    resume = Resume.objects.filter(user=request.user).order_by("-uploaded_at").first()
    if not resume:
        messages.warning(request, "Please upload a resume first to start a mock interview.")
        return redirect("upload")
    return redirect("mock_interview", resume_id=resume.id)


# =========================
# 🎓 UPSKILLING (HACKATHONS & COURSES)
# =========================
@login_required
@recruiter_only
def add_hackathon(request):
    if request.method == "POST":
        title = request.POST.get("title")
        organizer = request.POST.get("organizer")
        description = request.POST.get("description")
        link = request.POST.get("link")
        deadline = request.POST.get("deadline")
        
        Competition.objects.create(
            title=title,
            organizer=organizer,
            description=description,
            link=link,
            deadline=deadline,
            created_by=request.user
        )
        
        # Notify candidates
        notify_all_candidates(
            f"New Hackathon: {title}",
            f"{organizer} just posted a new hackathon. Register before {deadline}!",
            link="/hackathons/"
        )
        
        messages.success(request, "Hackathon posted successfully!")
        return redirect("hackathons")
    return render(request, "add_hackathon.html")


@login_required
@recruiter_only
def add_course(request):
    if request.method == "POST":
        title = request.POST.get("title")
        platform = request.POST.get("platform")
        link = request.POST.get("link")
        related_skill = request.POST.get("related_skill")
        
        Course.objects.create(
            title=title,
            platform=platform,
            link=link,
            related_skill=related_skill,
            created_by=request.user
        )
        
        # Notify candidates
        notify_all_candidates(
            f"New Course Available: {title}",
            f"Improve your {related_skill} skills with this new course on {platform}.",
            link="/courses/"
        )
        
        messages.success(request, "Course posted successfully!")
        return redirect("bridge_the_gap")
    return render(request, "add_course.html")


@login_required
@candidate_only
def join_hackathon(request, hack_id):
    hack = get_object_or_404(Competition, id=hack_id)
    hack.participants.add(request.user)
    
    # Notify creator (recruiter)
    if hack.created_by and hack.created_by != request.user:
        Notification.objects.create(
            user=hack.created_by,
            title="New Hackathon Participant",
            message=f"Candidate '{request.user.username}' has joined your hackathon: '{hack.title}'.",
            link="/hackathons/"
        )
        
    messages.success(request, f"You have registered for {hack.title}!")
    return redirect("hackathons")


@login_required
@candidate_only
def enroll_course(request, course_id):
    course = get_object_or_404(Course, id=course_id)
    course.students.add(request.user)
    
    # Notify creator (recruiter)
    if course.created_by and course.created_by != request.user:
        Notification.objects.create(
            user=course.created_by,
            title="New Course Enrollment",
            message=f"Candidate '{request.user.username}' has enrolled in your course: '{course.title}'.",
            link="/courses/"
        )
        
    messages.success(request, f"You have enrolled in {course.title}!")
    return redirect("bridge_the_gap")


# =========================
# 🔔 NOTIFICATION UTILITIES
# =========================
def notify_all_candidates(title, message, link=None):
    candidates = User.objects.filter(profile__role='candidate')
    for candidate in candidates:
        Notification.objects.create(
            user=candidate,
            title=title,
            message=message,
            link=link
        )


@login_required
def all_notifications(request):
    notifications = Notification.objects.filter(user=request.user).order_by('-created_at')
    # Mark all as read when they view this page
    notifications.update(is_read=True)
    return render(request, "notifications.html", {"notifications": notifications})


@login_required
def mark_notifications_read(request):
    if request.method == "POST":
        Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        return JsonResponse({"status": "success"})
    return JsonResponse({"status": "error"}, status=400)
