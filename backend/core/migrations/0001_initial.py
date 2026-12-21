from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="Organization", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("name", models.CharField(max_length=180)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("owner", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="owned_organizations", to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.CreateModel(name="Shop", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("name", models.CharField(max_length=120)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("organization", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="shops", to="core.organization")),
        ]),
        migrations.CreateModel(name="Membership", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("role", models.CharField(choices=[("OWNER", "Propriétaire"), ("ADMIN", "Administrateur"), ("SELLER", "Vendeur")], default="SELLER", max_length=12)),
            ("is_active", models.BooleanField(default=True)),
            ("shop", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="memberships", to="core.shop")),
            ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="shop_memberships", to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.AddConstraint(model_name="shop", constraint=models.UniqueConstraint(fields=("organization", "name"), name="unique_shop_per_organization")),
        migrations.AddConstraint(model_name="membership", constraint=models.UniqueConstraint(fields=("user", "shop"), name="unique_user_shop")),
    ]
