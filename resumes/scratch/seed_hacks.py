from resumes.models import Competition, User, Notification
from django.utils import timezone
import datetime

def run():
    # Find a recruiter or admin to be the creator
    recruiter = User.objects.filter(profile__role='recruiter').first() or User.objects.filter(is_superuser=True).first()
    
    if not recruiter:
        print("No recruiter or admin found to create posts.")
        return

    hacks = [
        ('Global AI Challenge 2026', 'Tech Innovators', 'A 48-hour hackathon to build the next generation of AI tools.', 'https://example.com/ai-hack', 30),
        ('Cyber Security Summit', 'SecureNet', 'Defend against simulated attacks in this high-stakes security competition.', 'https://example.com/cyber', 15),
        ('GreenTech Hack', 'EcoFuture', 'Build sustainable solutions for a greener planet.', 'https://example.com/green', 45)
    ]
    
    candidates = User.objects.filter(profile__role='candidate')
    
    for title, org, desc, link, days in hacks:
        Competition.objects.create(
            title=title,
            organizer=org,
            description=desc,
            link=link,
            deadline=timezone.now().date() + datetime.timedelta(days=days),
            created_by=recruiter
        )
        
        # Manually create notifications for all candidates
        for cand in candidates:
            Notification.objects.create(
                user=cand,
                title=f"New Hackathon: {title}",
                message=f"{org} just posted a new hackathon. Register now to showcase your skills!",
                link="/hackathons/"
            )
        print(f"Created: {title}")

if __name__ == "__main__":
    run()
