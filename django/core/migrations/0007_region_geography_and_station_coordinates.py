from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0006_mission")]

    operations = [
        migrations.AddField(model_name="station", name="elevation_m", field=models.PositiveIntegerField(blank=True, null=True)),
        migrations.AddField(model_name="station", name="map_x", field=models.FloatField(blank=True, null=True)),
        migrations.AddField(model_name="station", name="map_z", field=models.FloatField(blank=True, null=True)),
        migrations.AddField(model_name="region", name="area_km2_approx", field=models.PositiveIntegerField(blank=True, null=True)),
        migrations.AddField(model_name="region", name="centroid_x", field=models.FloatField(blank=True, null=True)),
        migrations.AddField(model_name="region", name="centroid_z", field=models.FloatField(blank=True, null=True)),
        migrations.AddField(model_name="region", name="landform", field=models.CharField(blank=True, max_length=60)),
        migrations.AddField(model_name="region", name="primary_elevation", field=models.CharField(blank=True, max_length=40)),
    ]
