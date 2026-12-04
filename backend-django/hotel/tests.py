"""Tests de l'API hôtel : auth, rôles Admin/Reader, règles métier, pagination."""
from datetime import date
from decimal import Decimal

from django.contrib.auth.models import Group, User
from rest_framework.test import APITestCase

from .models import Chambre, Client, Reservation, Service


class BaseAPITest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        admin_group = Group.objects.create(name="Admin")
        reader_group = Group.objects.create(name="Reader")
        cls.gerant = User.objects.create_user("gerant", password="x")  # Admin sans être superuser
        cls.gerant.groups.add(admin_group)
        cls.lecteur = User.objects.create_user("lecteur", password="x")
        cls.lecteur.groups.add(reader_group)

        cls.chambre = Chambre.objects.create(numero="101", capacite=2, prix_nuit=Decimal("65.00"))
        cls.chambre2 = Chambre.objects.create(numero="102", capacite=2, prix_nuit=Decimal("80.00"))
        cls.client_h = Client.objects.create(nom="Sophie Martin", email="sophie@example.local")

    def login(self, user):
        self.client.force_authenticate(user=user)

    def payload(self, **kw):
        data = {
            "client": self.client_h.id,
            "chambre": self.chambre.id,
            "date_arrivee": "2026-12-10",
            "date_depart": "2026-12-13",
            "nb_personnes": 2,
        }
        data.update(kw)
        return data


class AuthEtRolesTests(BaseAPITest):
    def test_sans_token_401(self):
        self.assertEqual(self.client.get("/api/chambres/").status_code, 401)

    def test_reader_lit_mais_n_ecrit_pas(self):
        self.login(self.lecteur)
        self.assertEqual(self.client.get("/api/clients/").status_code, 200)
        r = self.client.post("/api/clients/", {"nom": "X", "email": "x@x.fr"}, format="json")
        self.assertEqual(r.status_code, 403)

    def test_admin_ecrit(self):
        self.login(self.gerant)
        r = self.client.post("/api/clients/", {"nom": "X", "email": "x@x.fr"}, format="json")
        self.assertEqual(r.status_code, 201)

    def test_me_renvoie_le_role_reel(self):
        self.login(self.gerant)
        self.assertEqual(self.client.get("/api/auth/me/").json(), {"username": "gerant", "role": "Admin"})
        self.login(self.lecteur)
        self.assertEqual(self.client.get("/api/auth/me/").json(), {"username": "lecteur", "role": "Reader"})

    def test_me_sans_token_401(self):
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)


class ReservationTests(BaseAPITest):
    def setUp(self):
        self.login(self.gerant)

    def test_total_nuits_fois_prix(self):
        r = self.client.post("/api/reservations/", self.payload(), format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(Decimal(r.json()["total"]), Decimal("195.00"))  # 3 × 65

    def test_total_inclut_les_services(self):
        resa_id = self.client.post("/api/reservations/", self.payload(), format="json").json()["id"]
        r = self.client.post(
            "/api/services/",
            {"nom": "Spa", "prix": "25.00", "reservation": resa_id},
            format="json",
        )
        self.assertEqual(r.status_code, 201)
        self.assertEqual(Reservation.objects.get(pk=resa_id).total, Decimal("220.00"))
        Service.objects.get(pk=r.json()["id"]).delete()
        self.assertEqual(Reservation.objects.get(pk=resa_id).total, Decimal("195.00"))

    def test_depart_avant_arrivee_refuse(self):
        r = self.client.post(
            "/api/reservations/",
            self.payload(date_arrivee="2026-12-13", date_depart="2026-12-10"),
            format="json",
        )
        self.assertEqual(r.status_code, 400)

    def test_capacite_depassee_refusee(self):
        r = self.client.post("/api/reservations/", self.payload(nb_personnes=5), format="json")
        self.assertEqual(r.status_code, 400)

    def test_chevauchement_refuse(self):
        self.assertEqual(self.client.post("/api/reservations/", self.payload(), format="json").status_code, 201)
        r = self.client.post(
            "/api/reservations/",
            self.payload(date_arrivee="2026-12-12", date_depart="2026-12-15"),
            format="json",
        )
        self.assertEqual(r.status_code, 400)

    def test_jour_de_depart_libere_la_chambre(self):
        self.client.post("/api/reservations/", self.payload(), format="json")
        r = self.client.post(
            "/api/reservations/",
            self.payload(date_arrivee="2026-12-13", date_depart="2026-12-15"),
            format="json",
        )
        self.assertEqual(r.status_code, 201)

    def test_annulation_libere_la_chambre(self):
        resa_id = self.client.post("/api/reservations/", self.payload(), format="json").json()["id"]
        r = self.client.patch(f"/api/reservations/{resa_id}/", {"statut": "annulee"}, format="json")
        self.assertEqual(r.status_code, 200)
        r = self.client.post("/api/reservations/", self.payload(), format="json")
        self.assertEqual(r.status_code, 201)


class DisponibilitesTests(BaseAPITest):
    def setUp(self):
        self.login(self.lecteur)
        Reservation.objects.create(
            client=self.client_h, chambre=self.chambre,
            date_arrivee=date(2026, 12, 10), date_depart=date(2026, 12, 13), nb_personnes=2,
        )

    def numeros(self, query):
        r = self.client.get(f"/api/chambres/disponibles/?{query}")
        self.assertEqual(r.status_code, 200, r.content)
        return [c["numero"] for c in r.json()["results"]]

    def test_chambre_reservee_exclue(self):
        self.assertEqual(self.numeros("arrivee=2026-12-11&depart=2026-12-12"), ["102"])

    def test_autre_periode_tout_libre(self):
        self.assertEqual(self.numeros("arrivee=2026-12-20&depart=2026-12-22"), ["101", "102"])

    def test_parametres_invalides_400(self):
        for q in ("", "arrivee=2026-12-10", "arrivee=n-importe&depart=quoi", "arrivee=2026-12-13&depart=2026-12-10"):
            r = self.client.get(f"/api/chambres/disponibles/?{q}")
            self.assertEqual(r.status_code, 400, q)


class PaiementTests(BaseAPITest):
    def test_montant_negatif_refuse(self):
        self.login(self.gerant)
        resa = Reservation.objects.create(
            client=self.client_h, chambre=self.chambre,
            date_arrivee=date(2026, 12, 10), date_depart=date(2026, 12, 13), nb_personnes=2,
        )
        r = self.client.post("/api/paiements/", {"reservation": resa.id, "montant": "-5"}, format="json")
        self.assertEqual(r.status_code, 400)


class PaginationTests(BaseAPITest):
    def test_plus_de_20_clients_page_2_accessible(self):
        """Régression : l'agent bouclait à l'infini dès qu'il y avait > 20 éléments."""
        for i in range(25):
            Client.objects.create(nom=f"Client {i}", email=f"c{i}@example.local")
        self.login(self.lecteur)
        page1 = self.client.get("/api/clients/").json()
        self.assertEqual(page1["count"], 26)
        self.assertEqual(len(page1["results"]), 20)
        self.assertIn("page=2", page1["next"])
        page2 = self.client.get("/api/clients/?page=2").json()
        self.assertEqual(len(page2["results"]), 6)
        self.assertIsNone(page2["next"])
