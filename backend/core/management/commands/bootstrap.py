import getpass
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from core.models import Organization, Shop, Membership


class Command(BaseCommand):
    help = "Crée le premier propriétaire et la boutique GM (sans mot de passe en argument)."

    def add_arguments(self, parser):
        parser.add_argument("--username", required=True)

    @transaction.atomic
    def handle(self, *args, **options):
        username = options["username"].strip()
        if not username:
            raise CommandError("Nom d'utilisateur requis")
        User = get_user_model()
        if User.objects.exists() or Organization.objects.exists():
            raise CommandError("Initialisation refusée : des comptes ou organisations existent déjà.")
        password = getpass.getpass("Mot de passe du propriétaire : ")
        confirm = getpass.getpass("Confirmer le mot de passe : ")
        if password != confirm:
            raise CommandError("Les mots de passe ne correspondent pas")
        user = User(username=username)
        try:
            from django.contrib.auth.password_validation import validate_password
            validate_password(password, user=user)
        except Exception as exc:
            raise CommandError(str(exc)) from exc
        user.set_password(password)
        user.save()
        org = Organization.objects.create(name="MSF MOTORS", owner=user)
        shop = Shop.objects.create(organization=org, name="GM")
        Membership.objects.create(user=user, shop=shop, role=Membership.Role.OWNER)
        self.stdout.write(self.style.SUCCESS("Propriétaire créé, boutique GM initialisée."))
