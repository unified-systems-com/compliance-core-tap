from django.db import migrations, models

_HELP = (
    "When the product is a source package, the names of the binary packages the producer's source lists with it "
    "for this statement, one per package, as written. Null = the source pairs none with it (unobserved); [] = it "
    "states the product alone."
)


class Migration(migrations.Migration):

    dependencies = [
        ('compliance_core', '0005_finding_withdrawn_at'),
    ]

    operations = [
        migrations.AddField(
            model_name='compliancevexstatement',
            name='binary_packages',
            field=models.JSONField(blank=True, default=None, help_text=_HELP, null=True),
        ),
        migrations.AddField(
            model_name='historicalcompliancevexstatement',
            name='binary_packages',
            field=models.JSONField(blank=True, default=None, help_text=_HELP, null=True),
        ),
    ]
