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


class NotificationEvent(models.Model):
    """
    Represents an event received from another microservice.
    """

    event_id = models.CharField(max_length=100)
    event_type = models.CharField(max_length=100)
    source_service = models.CharField(max_length=100)
    # Algunos eventos no dicen todavía de qué usuario son.
    user_id = models.CharField(max_length=100, blank=True, default="")
    occurred_at = models.DateTimeField()
    payload = models.JSONField(default=dict, blank=True)

    class Meta:
        constraints = [
            # Cada micro pone sus propios ids: solo se repite si coincide también el origen.
            models.UniqueConstraint(
                fields=["source_service", "event_id"], name="unique_source_event"
            ),
        ]

    def __str__(self):
        return f"{self.event_type} ({self.source_service}: {self.event_id})"


class EmailDelivery(models.Model):
    """
    Tracks the email sent for a notification.
    """

    STATUS_CHOICES = [
        ("pending", "Pendiente"),
        ("sent", "Enviado"),
        ("failed", "Fallido"),
    ]

    # Una entrega por notificación. Si se borra la notificación, se borra también.
    notification = models.OneToOneField(
        Notification, on_delete=models.CASCADE, related_name="email_delivery"
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    attempt_count = models.PositiveIntegerField(default=0)
    last_attempt_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True, default="")

    def __str__(self):
        return f"{self.notification_id}: {self.status}"


class EmailQuota(models.Model):
    """
    Counts the emails sent to Brevo each day (UTC).
    """

    day = models.DateField(unique=True)
    used = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.day}: {self.used}"


class Circuit(models.Model):
    """
    State of the circuit breaker of an external service.
    """

    name = models.CharField(max_length=50, unique=True)
    # Fallos seguidos.
    failures = models.PositiveIntegerField(default=0)
    # Vacío: circuito cerrado. Con fecha: abierto, y desde entonces se puede probar otra vez.
    retry_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.name}: {'open' if self.retry_at else 'closed'}"
