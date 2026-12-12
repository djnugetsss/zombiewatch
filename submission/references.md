# References — ZombieWatch

Add each source the moment it is used (CLAUDE.md rule 5). Note what we used it for.

## Data sources
1. CAL FIRE Fire and Resource Assessment Program (FRAP). *California Historic Fire Perimeters* (layer `California_Fire_Perimeters__all_`), GeoPackage download `California_Historic_Fire_Perimeters_-4934337877712688794.gpkg`, records 1878–2025. https://www.fire.ca.gov/what-we-do/fire-resource-assessment-program/fire-perimeters. Downloaded 2026-12-11. *Used for: fire outlines, alarm and containment dates, acres (src/02_clean_perimeters.py).*
2. CAL FIRE FRAP. *Fire Perimeters* field metadata (CAUSE and OBJECTIVE code lists), as published in the California Dept. of Fish and Wildlife BIOS catalog, dataset ds396. https://filelib.wildlife.ca.gov/Public/BDB/GIS/BIOS/metadata/DS0396.html. Accessed 2026-12-11. *Used for: CAUSE 18 = "Escaped Prescribed Burn" and OBJECTIVE 2 = "Resource Benefit (Wildland Fire Use)", which we exclude.*
3. National Interagency Fire Center (NIFC), Wildland Fire Interagency Geospatial Services (WFIGS). *Wildland Fire Incident Locations* (all IRWIN wildland fire incidents, 2014–present), ArcGIS FeatureServer: https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/WFIGS_Incident_Locations/FeatureServer/0. California records (`POOState='US-CA'`) downloaded 2026-12-12. *Used for: each new fire's point of origin, joined to FRAP on IRWIN ID (src/01_download.py, src/04_label_reignitions.py).*
4. Open-Meteo Historical Weather API, https://open-meteo.com/en/docs/historical-weather-api (endpoint archive-api.open-meteo.com/v1/archive). Cite as: Zippenfenig, P. (2023). *Open-Meteo.com Weather API* [Computer software]. Zenodo. https://doi.org/10.5281/zenodo.7970649. Data licensed CC BY 4.0. Downloaded 2026-12-12. *Used for: hourly wind gusts, wind speed, wind direction and relative humidity for the 72 h after each fire's containment (src/05_weather.py).*
5. Hersbach, H., et al. (2020). The ERA5 global reanalysis. *Quarterly Journal of the Royal Meteorological Society*, 146(730), 1999–2049. https://doi.org/10.1002/qj.3803. *Used for: the reanalysis behind Open-Meteo's historical weather (explains why gusts are smoothed).*

## Software and map tiles
- Leaflet 1.9.4 (BSD-2-Clause), https://leafletjs.com. *Dashboard map.*
- Esri World Imagery and World Dark Gray Canvas basemaps (Esri, Maxar, Earthstar Geographics, HERE, Garmin, © OpenStreetMap contributors), https://www.arcgis.com/home/item.html?id=10df2279f9684e4a9f6a7f08febac2a9. *Dashboard basemaps (CARTO tiles now require an API key).*
- scikit-learn (Pedregosa et al., 2011, *JMLR* 12, 2825–2830) and XGBoost (Chen & Guestrin, 2016, *KDD*, https://doi.org/10.1145/2939672.2939785). *Models in src/07_train_eval.py.*

## Papers and reporting
<!-- Palisades/Lachman reporting, LAFD quote, Oakland 1991, Alaska holdover research, VIIRS 375 m specs, FIRMS, USFS RDS-2025-0011, Open-Meteo -->
