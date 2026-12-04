"""Admin Django pour les modèles de l'hôtel."""
from django.contrib import admin

from .models import Chambre, Client, Paiement, Reservation, Service


@admin.register(Chambre)
class ChambreAdmin(admin.ModelAdmin):
    list_display = ("numero", "type", "capacite", "prix_nuit", "statut")
    list_filter = ("type", "statut")
    search_fields = ("numero",)


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ("nom", "email", "telephone")
    search_fields = ("nom", "email")


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ("id", "client", "chambre", "date_arrivee", "date_depart", "statut", "nb_personnes", "total")
    list_filter = ("statut", "chambre__type")
    search_fields = ("client__nom", "client__email", "chambre__numero")
    readonly_fields = ("total",)


@admin.register(Paiement)
class PaiementAdmin(admin.ModelAdmin):
    list_display = ("id", "reservation", "montant", "methode", "statut", "date_paiement")
    list_filter = ("methode", "statut")
    search_fields = ("reservation__client__nom",)


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ("nom", "prix", "reservation")
    list_filter = ("reservation",)
    search_fields = ("nom", "description")
