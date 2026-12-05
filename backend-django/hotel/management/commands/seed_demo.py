"""Commande : python manage.py seed_demo

Crée des données de démonstration (idempotente : relançable sans doublons) :
chambres, clients, réservations, paiements, services,
groupes Admin / Reader et comptes démo locaux :
  - admin  / admin123  (groupe Admin, superuser)
  - reader / reader123 (groupe Reader, lecture seule)
Comptes de démo locaux uniquement — à changer, jamais en production.
"""
from datetime import date
from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand
from django.db import transaction

from hotel.models import Chambre, Client, Paiement, Reservation, Service


class Command(BaseCommand):
    help = "Crée les données de démo (chambres, clients, réservations, paiements, services, groupes et comptes démo)."

    @transaction.atomic
    def handle(self, *args, **options):
        # --- Groupes ---
        admin_group, _ = Group.objects.get_or_create(name="Admin")
        reader_group, _ = Group.objects.get_or_create(name="Reader")
        self.stdout.write("Groupes Admin / Reader : OK")

        # --- Comptes démo (idempotents, mot de passe réinitialisé à chaque seed) ---
        admin_user, _ = User.objects.get_or_create(
            username="admin", defaults={"email": "admin@example.local", "is_staff": True, "is_superuser": True}
        )
        admin_user.set_password("admin123")
        admin_user.is_staff = True
        admin_user.is_superuser = True
        admin_user.save()
        admin_user.groups.add(admin_group)

        reader_user, _ = User.objects.get_or_create(
            username="reader", defaults={"email": "reader@example.local"}
        )
        reader_user.set_password("reader123")
        reader_user.save()
        reader_user.groups.add(reader_group)
        self.stdout.write("Comptes démo : admin/admin123 (Admin), reader/reader123 (Reader)")

        # --- Chambres (~8, types variés, 60–250 €/nuit) ---
        chambres = {}
        for numero, type_, capacite, prix, statut, photo in [
            ("101", Chambre.Type.STANDARD, 2, "65.00", Chambre.Statut.LIBRE, "/chambres/101.jpg"),
            ("102", Chambre.Type.STANDARD, 2, "75.00", Chambre.Statut.LIBRE, "/chambres/102.jpg"),
            ("201", Chambre.Type.DELUXE, 2, "120.00", Chambre.Statut.LIBRE, "/chambres/201.webp"),
            ("202", Chambre.Type.DELUXE, 3, "135.00", Chambre.Statut.LIBRE, "/chambres/202.webp"),
            ("301", Chambre.Type.SUITE, 2, "220.00", Chambre.Statut.LIBRE, "/chambres/301.jpg"),
            ("302", Chambre.Type.SUITE, 4, "250.00", Chambre.Statut.OCCUPEE, "/chambres/302.webp"),
            ("401", Chambre.Type.FAMILIALE, 4, "180.00", Chambre.Statut.LIBRE, "/chambres/401.jpg"),
            ("402", Chambre.Type.FAMILIALE, 5, "150.00", Chambre.Statut.MAINTENANCE, "/chambres/402.png"),
        ]:
            chambres[numero], _ = Chambre.objects.get_or_create(
                numero=numero,
                defaults={"type": type_, "capacite": capacite,
                          "prix_nuit": Decimal(prix), "statut": statut,
                          "photo_url": photo},
            )

        # --- Clients (~5) ---
        clients = {}
        for nom, email, tel in [
            ("Sophie Martin", "sophie.martin@example.local", "06 12 34 56 78"),
            ("Karim Haddad", "karim.haddad@example.local", "06 23 45 67 89"),
            ("Emma Dubois", "emma.dubois@example.local", "06 34 56 78 90"),
            ("Lucas Bernard", "lucas.bernard@example.local", "06 45 67 89 01"),
            ("Sara Benali", "sara.benali@example.local", "06 56 78 90 12"),
        ]:
            clients[email], _ = Client.objects.get_or_create(
                email=email, defaults={"nom": nom, "telephone": tel}
            )

        # --- Réservations (~5, dates en 2026, statuts variés) ---
        # La réservation annulée (chambre 101, 11–12 mars) chevauche la
        # confirmée (10–13 mars) : c'est autorisé, seules deux confirmées
        # ne peuvent pas se chevaucher.
        reservations = {}
        for cle, email, numero, arrivee, depart, statut, nb in [
            ("r1", "sophie.martin@example.local", "101", date(2026, 3, 10), date(2026, 3, 13), Reservation.Statut.CONFIRMEE, 2),
            ("r2", "karim.haddad@example.local", "201", date(2026, 4, 5), date(2026, 4, 8), Reservation.Statut.CONFIRMEE, 2),
            ("r3", "emma.dubois@example.local", "301", date(2026, 5, 1), date(2026, 5, 4), Reservation.Statut.TERMINEE, 2),
            ("r4", "lucas.bernard@example.local", "101", date(2026, 3, 11), date(2026, 3, 12), Reservation.Statut.ANNULEE, 1),
            ("r5", "sara.benali@example.local", "401", date(2026, 6, 15), date(2026, 6, 20), Reservation.Statut.CONFIRMEE, 4),
        ]:
            reservations[cle], _ = Reservation.objects.get_or_create(
                client=clients[email], chambre=chambres[numero],
                date_arrivee=arrivee, date_depart=depart,
                defaults={"statut": statut, "nb_personnes": nb},
            )

        # --- Services (rattachés : ils entrent dans le total) ---
        for nom, prix, desc, cle_resa in [
            ("Petit-déjeuner", "12.00", "Petit-déjeuner buffet pour 1 personne.", "r1"),
            ("Parking", "8.00", "Place de parking souterrain pour 1 nuit.", "r1"),
            ("Spa", "25.00", "Accès spa et hammam (1 séance).", "r2"),
            ("Petit-déjeuner", "12.00", "Petit-déjeuner buffet pour 1 personne.", "r3"),
            ("Dîner gastronomique", "45.00", "Menu gastronomique au restaurant de l'hôtel.", "r5"),
        ]:
            Service.objects.get_or_create(
                nom=nom, reservation=reservations[cle_resa],
                defaults={"prix": Decimal(prix), "description": desc},
            )

        # Service au catalogue, sans réservation (FK nullable).
        Service.objects.get_or_create(
            nom="Navette aéroport", reservation=None,
            defaults={"prix": Decimal("15.00"), "description": "Navette entre l'hôtel et l'aéroport."},
        )

        # Recalcule les totaux (les services créés après la réservation
        # ont mis à jour le total via Service.save, on sécurise ici).
        for resa in reservations.values():
            resa.recalculer_total()

        # --- Paiements ---
        for cle_resa, montant, methode, statut in [
            ("r1", "215.00", Paiement.Methode.CARTE, Paiement.Statut.PAYE),       # 3×65 + 12 + 8
            ("r2", "385.00", Paiement.Methode.CARTE, Paiement.Statut.PAYE),       # 3×120 + 25
            ("r3", "672.00", Paiement.Methode.VIREMENT, Paiement.Statut.PAYE),    # 3×220 + 12
            ("r5", "945.00", Paiement.Methode.CARTE, Paiement.Statut.EN_ATTENTE),  # 5×180 + 45
        ]:
            Paiement.objects.get_or_create(
                reservation=reservations[cle_resa], montant=Decimal(montant),
                methode=methode, defaults={"statut": statut},
            )

        self.stdout.write(self.style.SUCCESS(
            f"Seed terminé : {Chambre.objects.count()} chambres, "
            f"{Client.objects.count()} clients, {Reservation.objects.count()} réservations, "
            f"{Paiement.objects.count()} paiements, {Service.objects.count()} services."
        ))
