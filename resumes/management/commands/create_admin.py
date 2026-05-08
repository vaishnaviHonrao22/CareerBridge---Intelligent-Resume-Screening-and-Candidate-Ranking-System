from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from resumes.models import Profile


class Command(BaseCommand):
    help = 'Creates a default admin superuser if one does not already exist'

    def handle(self, *args, **options):
        username = 'admin'
        password = 'admin123'
        email = 'admin@resumescreener.com'

        if User.objects.filter(username=username).exists():
            self.stdout.write(self.style.WARNING(f'Admin user "{username}" already exists. Resetting password...'))
            user = User.objects.get(username=username)
            user.set_password(password)
            user.save()
        else:
            user = User.objects.create_superuser(
                username=username,
                email=email,
                password=password,
            )
            self.stdout.write(self.style.SUCCESS(f'Superuser "{username}" created successfully.'))

        # Ensure profile exists and has admin role
        profile, created = Profile.objects.get_or_create(user=user)
        profile.role = 'admin'
        profile.save()

        self.stdout.write(self.style.SUCCESS('Profile role set to "admin".'))
        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS('=' * 40))
        self.stdout.write(self.style.SUCCESS(f'  Username : {username}'))
        self.stdout.write(self.style.SUCCESS(f'  Password : {password}'))
        self.stdout.write(self.style.SUCCESS('=' * 40))
