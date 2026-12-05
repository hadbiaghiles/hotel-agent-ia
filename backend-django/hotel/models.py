"""Modèles métier : hôtel et réservations."""
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Chambre(models.Model):
    """Chambre de l'hôtel."""

    class Type(models.TextChoices):
        STANDARD = "Standard", "Standard"
        DELUXE = "Deluxe", "Deluxe"
        SUITE = "Suite", "Suite"
        FAMILIALE = "Familiale", "Familiale"

    class Statut(models.TextChoices):
        LIBRE = "libre", "Libre"
        OCCUPEE = "occupee", "Occupée"
        MAINTENANCE = "maintenance", "En maintenance"

    numero = models.CharField(max_length=10, unique=True, help_text="Ex. 101, 201")
    type = models.CharField(max_length=20, choices=Type.choices, default=Type.STANDARD)
    capacite = models.PositiveIntegerField(default=2, help_text="Nombre max de personnes")
    prix_nuit = models.DecimalField(max_digits=8, decimal_places=2, help_text="Prix par nuit en €")
    photo_url = models.CharField(max_length=500, blank=True, default="", help_text="Photo de la chambre (ex. /chambres/101.jpg ou URL externe)")
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.LIBRE)

    class Meta:
        verbose_name = "Chambre"
        ordering = ["numero"]

    def __str__(self):
        return f"Chambre {self.numero} ({self.type}, {self.prix_nuit} €/nuit, {self.get_statut_display()})"

    def est_disponible(self, arrivee, depart):
        """Vrai si la chambre est libre et sans réservation confirmée chevauchante."""
        if self.statut != self.Statut.LIBRE:
            return False
        return not self.reservations.filter(
            statut=Reservation.Statut.CONFIRMEE,
            date_arrivee__lt=depart,
            date_depart__gt=arrivee,
        ).exists()


class Client(models.Model):
    """Client de l'hôtel."""

    nom = models.CharField(max_length=150)
    email = models.EmailField(unique=True)
    telephone = models.CharField(max_length=20, blank=True)

    class Meta:
        verbose_name = "Client"
        ordering = ["nom"]

    def __str__(self):
        return f"{self.nom} ({self.email})"


class Reservation(models.Model):
    """Réservation d'une chambre par un client."""

    class Statut(models.TextChoices):
        CONFIRMEE = "confirmee", "Confirmée"
        ANNULEE = "annulee", "Annulée"
        TERMINEE = "terminee", "Terminée"

    client = models.ForeignKey(Client, on_delete=models.PROTECT, related_name="reservations")
    chambre = models.ForeignKey(Chambre, on_delete=models.PROTECT, related_name="reservations")
    date_arrivee = models.DateField()
    date_depart = models.DateField()
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.CONFIRMEE)
    nb_personnes = models.PositiveIntegerField(default=1)
    # Total stocké, recalculé à chaque sauvegarde :
    # nuits × prix_nuit + somme des services de la réservation.
    total = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"), editable=False)
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Réservation"
        ordering = ["-date_arrivee"]

    def __str__(self):
        return (
            f"Réservation #{self.pk} — {self.client} / chambre {self.chambre.numero} "
            f"du {self.date_arrivee} au {self.date_depart} ({self.get_statut_display()})"
        )

    @property
    def nb_nuits(self):
        if self.date_arrivee and self.date_depart:
            return (self.date_depart - self.date_arrivee).days
        return 0

    def calculer_total(self):
        """nuits × prix_nuit + somme des services rattachés."""
        nuits = self.nb_nuits
        base = Decimal(nuits) * self.chambre.prix_nuit if self.chambre_id else Decimal("0.00")
        # Pas encore de PK (création) : aucun service ne peut être rattaché.
        if not self.pk:
            return base
        services = sum((s.prix for s in self.services.all()), Decimal("0.00"))
        return base + services

    def clean(self):
        super().clean()
        # 1. La date de départ doit être après la date d'arrivée.
        if self.date_arrivee and self.date_depart and self.date_depart <= self.date_arrivee:
            raise ValidationError(
                {"date_depart": "La date de départ doit être après la date d'arrivée."}
            )
        # 2. Le nombre de personnes ne doit pas dépasser la capacité de la chambre.
        if self.chambre_id and self.nb_personnes and self.nb_personnes > self.chambre.capacite:
            raise ValidationError(
                {"nb_personnes": "Le nombre de personnes dépasse la capacité de la chambre "
                                 f"({self.chambre.capacite} personnes max)."}
            )
        # 3. Pas de double réservation : une chambre ne peut pas avoir deux
        #    réservations confirmées qui se chevauchent.
        if (
            self.statut == self.Statut.CONFIRMEE
            and self.chambre_id
            and self.date_arrivee
            and self.date_depart
        ):
            chevauchement = Reservation.objects.filter(
                chambre_id=self.chambre_id,
                statut=self.Statut.CONFIRMEE,
                date_arrivee__lt=self.date_depart,
                date_depart__gt=self.date_arrivee,
            ).exclude(pk=self.pk).exists()
            if chevauchement:
                raise ValidationError(
                    "Cette chambre est déjà réservée (réservation confirmée) sur ces dates."
                )

    def save(self, *args, **kwargs):
        self.full_clean()
        self.total = self.calculer_total()
        super().save(*args, **kwargs)

    def recalculer_total(self):
        """Recalcule et sauvegarde le total (après ajout/suppression d'un service)."""
        self.total = self.calculer_total()
        super().save(update_fields=["total", "modifie_le"])


class Paiement(models.Model):
    """Paiement d'une réservation."""

    class Methode(models.TextChoices):
        CARTE = "carte", "Carte bancaire"
        ESPECES = "especes", "Espèces"
        VIREMENT = "virement", "Virement"

    class Statut(models.TextChoices):
        PAYE = "paye", "Payé"
        EN_ATTENTE = "en_attente", "En attente"
        REMBOURSE = "rembourse", "Remboursé"

    reservation = models.ForeignKey(Reservation, on_delete=models.CASCADE, related_name="paiements")
    montant = models.DecimalField(max_digits=10, decimal_places=2, help_text="Montant en €")
    methode = models.CharField(max_length=20, choices=Methode.choices, default=Methode.CARTE)
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.EN_ATTENTE)
    date_paiement = models.DateField(default=timezone.now)

    class Meta:
        verbose_name = "Paiement"
        ordering = ["-date_paiement"]

    def __str__(self):
        return f"Paiement {self.montant} € ({self.get_methode_display()}, {self.get_statut_display()}) — réservation #{self.reservation_id}"

    def clean(self):
        super().clean()
        if self.montant is not None and self.montant <= 0:
            raise ValidationError({"montant": "Le montant du paiement doit être supérieur à 0."})


class Service(models.Model):
    """Service facturé (optionnel) rattaché à une réservation.

    La réservation est nullable : un service peut exister au catalogue
    sans être rattaché à une réservation.
    """

    nom = models.CharField(max_length=100)
    prix = models.DecimalField(max_digits=8, decimal_places=2, help_text="Prix en €")
    description = models.TextField(blank=True)
    reservation = models.ForeignKey(
        Reservation, on_delete=models.SET_NULL, null=True, blank=True, related_name="services"
    )

    class Meta:
        verbose_name = "Service"
        ordering = ["nom"]

    def __str__(self):
        if self.reservation_id:
            return f"{self.nom} ({self.prix} €) — réservation #{self.reservation_id}"
        return f"{self.nom} ({self.prix} €)"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.reservation_id:
            self.reservation.recalculer_total()

    def delete(self, *args, **kwargs):
        reservation = self.reservation
        super().delete(*args, **kwargs)
        if reservation is not None:
            reservation.recalculer_total()
