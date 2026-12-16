from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver

class User(AbstractUser):
    avatar = models.ImageField(upload_to="avatars/", blank=True)
    bio = models.CharField(max_length=300, blank=True)
    # Keep this clean!


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    chat_bubble_color = models.CharField(max_length=7, default="#2a2a2a")
    
    typing_mode = models.CharField(
    max_length=8,
    choices=[("live", "Live"), ("delayed", "Delayed"), ("off", "Off")],
    default="live",
    )
    watch_mode = models.CharField(
        max_length=8,
        choices=[("public", "Public"), ("members", "Logged-in users"), ("private", "Private")],
        default="public",
    )
    show_in_rankings = models.BooleanField(default=True)
    allow_comments = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.user.username}'s Profile"

# Automatically create a Profile whenever a User is created
@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.get_or_create(user=instance)