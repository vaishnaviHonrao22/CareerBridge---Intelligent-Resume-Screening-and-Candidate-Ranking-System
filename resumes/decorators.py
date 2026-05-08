from django.http import HttpResponse


def admin_only(view_func):
    def wrapper(request, *args, **kwargs):
        if hasattr(request.user, "profile") and request.user.profile.role == "admin":
            return view_func(request, *args, **kwargs)
        return HttpResponse("Access Denied (Admin only)")

    return wrapper


def recruiter_only(view_func):
    def wrapper(request, *args, **kwargs):
        if hasattr(request.user, "profile") and request.user.profile.role == "recruiter":
            return view_func(request, *args, **kwargs)
        return HttpResponse("Access Denied (Recruiter only)")

    return wrapper


def candidate_only(view_func):
    def wrapper(request, *args, **kwargs):
        if hasattr(request.user, "profile") and request.user.profile.role == "candidate":
            return view_func(request, *args, **kwargs)
        return HttpResponse("Access Denied (Candidate only)")

    return wrapper
