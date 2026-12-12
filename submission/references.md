# References — ZombieWatch

Add each source the moment it is used (CLAUDE.md rule 5). Note what we used it for.

## Data sources
1. CAL FIRE Fire and Resource Assessment Program (FRAP). *California Historic Fire Perimeters* (layer `California_Fire_Perimeters__all_`), GeoPackage download `California_Historic_Fire_Perimeters_-4934337877712688794.gpkg`, records 1878–2025. https://www.fire.ca.gov/what-we-do/fire-resource-assessment-program/fire-perimeters. Downloaded 2026-12-11. *Used for: fire outlines, alarm and containment dates, acres (src/02_clean_perimeters.py).*
2. CAL FIRE FRAP. *Fire Perimeters* field metadata (CAUSE and OBJECTIVE code lists), as published in the California Dept. of Fish and Wildlife BIOS catalog, dataset ds396. https://filelib.wildlife.ca.gov/Public/BDB/GIS/BIOS/metadata/DS0396.html. Accessed 2026-12-11. *Used for: CAUSE 18 = "Escaped Prescribed Burn" and OBJECTIVE 2 = "Resource Benefit (Wildland Fire Use)", which we exclude.*
3. National Interagency Fire Center (NIFC), Wildland Fire Interagency Geospatial Services (WFIGS). *Wildland Fire Incident Locations* (all IRWIN wildland fire incidents, 2014–present), ArcGIS FeatureServer: https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/WFIGS_Incident_Locations/FeatureServer/0. California records (`POOState='US-CA'`) downloaded 2026-12-12. *Used for: each new fire's point of origin, joined to FRAP on IRWIN ID (src/01_download.py, src/04_label_reignitions.py).*

## Papers and reporting
<!-- Palisades/Lachman reporting, LAFD quote, Oakland 1991, Alaska holdover research, VIIRS 375 m specs, FIRMS, USFS RDS-2025-0011, Open-Meteo -->
