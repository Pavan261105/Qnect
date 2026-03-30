from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model

User = get_user_model()


class Command(BaseCommand):
    help = 'Create a superuser with phone'

    def handle(self, *args, **kwargs):
        phone = "9979412610"
        password = "pavan"
        username = "pavan123"

        if User.objects.filter(phone=phone).exists():
            self.stdout.write(self.style.WARNING("Superuser already exists"))
            return

        user = User.objects.create_superuser(
            phone=phone,
            username=username,
            password=password,
            role='admin'  # based on your model
        )

        self.stdout.write(self.style.SUCCESS(f"Superuser created: {phone}"))