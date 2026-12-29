from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0002_user_full_name")]
    operations = [
        migrations.AddField(
            model_name="user",
            name="neon_subject",
            field=models.CharField(max_length=255, unique=True, null=True, blank=True),
        )
    ]
