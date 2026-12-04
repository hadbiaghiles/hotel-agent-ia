"""Serializers DRF pour les modèles de l'hôtel."""
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import Chambre, Client, Paiement, Reservation, Service


class ChambreSerializer(serializers.ModelSerializer):
    class Meta:
        model = Chambre
        fields = "__all__"


class ClientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Client
        fields = "__all__"


class ReservationSerializer(serializers.ModelSerializer):
    client_nom = serializers.CharField(source="client.nom", read_only=True)
    chambre_numero = serializers.CharField(source="chambre.numero", read_only=True)
    nb_nuits = serializers.IntegerField(read_only=True)

    class Meta:
        model = Reservation
        fields = "__all__"
        read_only_fields = ("total",)

    def validate(self, attrs):
        # Fusionne les valeurs fournies avec celles de l'instance (PATCH partiel),
        # sinon les défauts du modèle (statut=confirmee, nb_personnes=1).
        def val(champ, defaut=None):
            if champ in attrs:
                return attrs[champ]
            if self.instance is not None:
                return getattr(self.instance, champ, defaut)
            return defaut

        date_arrivee = val("date_arrivee")
        date_depart = val("date_depart")
        chambre = val("chambre")
        statut = val("statut", Reservation.Statut.CONFIRMEE)
        nb_personnes = val("nb_personnes", 1)

        if date_arrivee and date_depart and date_depart <= date_arrivee:
            raise serializers.ValidationError(
                {"date_depart": "La date de départ doit être après la date d'arrivée."}
            )
        if chambre and nb_personnes and nb_personnes > chambre.capacite:
            raise serializers.ValidationError(
                {"nb_personnes": "Le nombre de personnes dépasse la capacité de la chambre "
                                 f"({chambre.capacite} personnes max)."}
            )
        if (
            statut == Reservation.Statut.CONFIRMEE
            and chambre
            and date_arrivee
            and date_depart
        ):
            chevauchement = Reservation.objects.filter(
                chambre=chambre,
                statut=Reservation.Statut.CONFIRMEE,
                date_arrivee__lt=date_depart,
                date_depart__gt=date_arrivee,
            )
            if self.instance is not None:
                chevauchement = chevauchement.exclude(pk=self.instance.pk)
            if chevauchement.exists():
                raise serializers.ValidationError(
                    "Cette chambre est déjà réservée (réservation confirmée) sur ces dates."
                )
        return attrs

    # Défense en profondeur : le modèle valide aussi en save() (full_clean).
    # Une ValidationError Django levée là doit devenir une 400 DRF, pas une 500.
    def create(self, validated_data):
        try:
            return super().create(validated_data)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict or exc.messages)

    def update(self, instance, validated_data):
        try:
            return super().update(instance, validated_data)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict or exc.messages)


class PaiementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Paiement
        fields = "__all__"

    def validate_montant(self, value):
        if value <= 0:
            raise serializers.ValidationError("Le montant du paiement doit être supérieur à 0.")
        return value


class ServiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Service
        fields = "__all__"
