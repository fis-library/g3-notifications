from django.db import models


class Notification(models.Model):
    """
    Represents a notification received by a user.
    """

    TYPE_CHOICES = [
        ("book_completed", "Libro completado"),
        ("club_activity", "Actividad de club"),
        ("recommendation", "Recomendación"),
        ("loan_reminder", "Recordatorio de préstamo"),
    ]

    user_id = models.CharField(max_length=100)
    type = models.CharField(max_length=50, choices=TYPE_CHOICES)
    title = models.CharField(max_length=150)
    message = models.TextField()

    source_service = models.CharField(max_length=100)
    event_id = models.CharField(max_length=100)

    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            # Un mismo evento puede avisar a varios usuarios, pero solo una vez a cada uno.
            models.UniqueConstraint(
                fields=["user_id", "event_id"], name="unique_user_event"
            ),
        ]
        indexes = [
            models.Index(fields=["user_id", "-created_at"], name="user_recent_idx"),
        ]

    def __str__(self):
        return self.title


class NotificationPreference(models.Model):
    """
    Stores notification preferences for each user.
    """

    user_id = models.CharField(max_length=100, unique=True)

    in_app = models.BooleanField(default=True)
    email = models.BooleanField(default=False)

    book_completed = models.BooleanField(default=True)
    club_activity = models.BooleanField(default=True)
    recommendations = models.BooleanField(default=True)
    loan_reminder = models.BooleanField(default=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Preferences: {self.user_id}"
