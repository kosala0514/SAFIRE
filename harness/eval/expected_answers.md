# Expected answers (draft, to check by hand)

Computed from the raw downloads only (259 files, digest `cc0bb0ddb37cb6af`).

## Rules used (check these first)

- Times are UTC. Distances are straight lines in EPSG:3310; inside a perimeter counts as 0 km.
- Fire without a perimeter: hotspots within 5 km of the incident point, from 00:00 UTC on the discovery date through the out, containment or control date (else 3 days after), unless a perimeter fire claims them.
- Trend: change above 10% is increasing or decreasing; under 3 detections in both periods together is not enough data.
- Schools include public and private schools.
- Weather: readings with quality code 2, 3, 6, 7 are left out. Each variable comes from the nearest station that has it, closest to the time.

## cq1

When was the Elephant fire of 2026 recorded as discovered, and when and by which satellite was the first hotspot detected within 1 km of it?

- discovered: 2026-07-11T20:27:00Z
- first_hotspot: time: 2026-07-11T21:22:00Z; satellite: NOAA-20; lat: 39.70293; lon: -120.19848; distance_km: 0.0
- has_perimeter: True
- earlier_hotspots_before_discovery_date: 0

- Checked

## cq2

What are the incident type, size and containment date of the Elephant fire of 2026, and its reported percent contained and fire behaviour, and its peak fire radiative power?

- type: Wildfire
- size_ha: 5637.271
- contained_at: 2026-08-01T01:00:00Z
- percent_contained: 100
- behaviour: Minimal
- peak_frp_mw: 516.8 (checked)
- peak_frp_at: 2026-07-11T23:01:00Z (checked)
- peak_frp_sensor: MODIS (checked)

- Checked - CAL FIRE reports that the Elephant Fire reached 100% containment on July 26, 2026 (listed as 07/27/2026 12:45 AM on the incident page), whereas your draft has contained_at: 2026-08-01T01:00:00Z. That difference is likely just from your raw download's update timestamp, but worth confirming against the source file.

## cq3

Over the 48 hours before 2026-07-16 00:00 UTC, is the activity of the Elephant fire of 2026 increasing, stable or decreasing compared with the preceding 48 hours?

- MODIS: previous_count: 0; last_count: 1; previous_frp_mw: 0; last_frp_mw: 79.1; count_trend: not enough data; frp_trend: not enough data
- VIIRS: previous_count: 27; last_count: 4; previous_frp_mw: 217.39; last_frp_mw: 12.56; count_trend: decreasing; frp_trend: decreasing

- Checked

## cq4

What weather was observed at the station nearest site S within 50 km and 4 hours of 2026-07-16 00:00 UTC?

- temperature: distance_km: 45.557; minutes_from_t: 10.0; station: TRUCKEE AP; value: 28.0; observed_at: 2026-07-15T23:50:00Z
- relative_humidity: distance_km: 45.557; minutes_from_t: 10.0; station: TRUCKEE AP; value: 23.0; observed_at: 2026-07-15T23:50:00Z
- wind_speed: distance_km: 45.557; minutes_from_t: 10.0; station: TRUCKEE AP; value: 3.6; observed_at: 2026-07-15T23:50:00Z
- wind_direction: distance_km: 45.557; minutes_from_t: 10.0; station: TRUCKEE AP; value: 220.0; observed_at: 2026-07-15T23:50:00Z
- precipitation: distance_km: 26.666; minutes_from_t: 0.0; station: SIERRAVILLE RS; value: 0.0; observed_at: 2026-07-16T00:00:00Z

- Checked

## cq5

Which schools and hospitals lie inside the mapped perimeter of the Elephant fire of 2026 or within 10 km of it?

- measured_from: perimeter
- places: 6
  - name: EASTERN PLUMAS HOSPITAL-LOYALTON CAMPUS; type: Hospital; distance_km: 3.564
  - name: SIERRA PASS (CONTINUATION); type: School; distance_km: 3.644
  - name: LOYALTON HIGH; type: School; distance_km: 3.646
  - name: SIERRA COUNTY SPECIAL EDUCATION; type: School; distance_km: 3.722
  - name: SIERRA COUNTY OPPORTUNITY; type: School; distance_km: 3.785
  - name: LOYALTON ELEMENTARY; type: School; distance_km: 3.814

- Checked

## cq6

Which satellite hotspots were detected within 5 km of site S in the 48 hours before 2026-07-16 00:00 UTC?

- time: 2026-07-14T21:12:00Z; satellite: NOAA-21; lat: 39.72929; lon: -120.12706; confidence: low; frpMW: 10.37; type: presumed vegetation fire; distance_km: 0.249
- time: 2026-07-14T23:17:00Z; satellite: Aqua; lat: 39.7241; lon: -120.1202; confidence: high; frpMW: 79.1; type: presumed vegetation fire; distance_km: 0.723
- time: 2026-07-15T09:31:00Z; satellite: NOAA-21; lat: 39.72647; lon: -120.12141; confidence: nominal; frpMW: 0.78; type: presumed vegetation fire; distance_km: 0.444
- time: 2026-07-15T09:31:00Z; satellite: NOAA-21; lat: 39.72711; lon: -120.12773; confidence: nominal; frpMW: 0.78; type: presumed vegetation fire; distance_km: 0.425
- time: 2026-07-15T10:25:00Z; satellite: NOAA-20; lat: 39.72982; lon: -120.12423; confidence: nominal; frpMW: 0.63; type: presumed vegetation fire; distance_km: 0.0

- Checked

## cq7

Which of the hotspots within 5 km of site S in the 48 hours before 2026-07-16 00:00 UTC fall inside, or within 1 km of, the mapped perimeter of a wildfire?

- time: 2026-07-14T21:12:00Z; satellite: NOAA-21; lat: 39.72929; lon: -120.12706; fire: ELEPHANT; perimeter_km: 0.0
- time: 2026-07-14T23:17:00Z; satellite: Aqua; lat: 39.7241; lon: -120.1202; fire: ELEPHANT; perimeter_km: 0.0
- time: 2026-07-15T09:31:00Z; satellite: NOAA-21; lat: 39.72647; lon: -120.12141; fire: ELEPHANT; perimeter_km: 0.0
- time: 2026-07-15T09:31:00Z; satellite: NOAA-21; lat: 39.72711; lon: -120.12773; fire: ELEPHANT; perimeter_km: 0.0
- time: 2026-07-15T10:25:00Z; satellite: NOAA-20; lat: 39.72982; lon: -120.12423; fire: ELEPHANT; perimeter_km: 0.0

- Checked

## cq8

Which fire stations lie inside the mapped perimeter of the Elephant fire of 2026 or within 10 km of it?

- measured_from: perimeter
- places: 3
  - name: LOYALTON FIRE DEPARTMENT; type: FireStation; distance_km: 3.929
  - name: SIERRA VALLEY FIRE PROTECTION DISTRICT; type: FireStation; distance_km: 4.711
  - name: LOYALTON FIRE DEPARTMENT STATION 2; type: FireStation; distance_km: 5.539

- Checked

## cq9

According to the NOAA-20 FIRMS record, was detection HS0001547 at 39.70293, -120.19848 on 2026-07-11T21:22:00Z flagged as a day or night detection?

- time: 2026-07-11T21:22:00Z
- satellite: NOAA-20
- lat: 39.70293
- lon: -120.19848
- day_or_night: day

- Checked

## empty

Which satellite hotspots were detected within 5 km of site S in the 48 hours before 2026-07-05 00:00 UTC?

- Nothing found.

- Checked

## no-perimeter cq1

When was the LAC-228723 fire of 2026 recorded as discovered, and when and by which satellite was the first hotspot detected?

- discovered: 2026-07-01T17:50:48Z
- first_hotspot: time: 2026-07-01T09:48:00Z; satellite: NOAA-20; lat: 34.56808; lon: -118.1523; distance_km: 2.958
- has_perimeter: False

- Checked - The first hotspot (2026-07-01T09:48:00Z) is about 8 hours before discovered: 2026-07-01T17:50:48Z. It satisfies your stated rule if you filter by UTC calendar date (2026-07-01), so just confirm that's intentional.

## no-perimeter cq3

Over the 48 hours before 2026-07-04 00:00 UTC, is the activity of the LAC-228723 fire of 2026 increasing, stable or decreasing?

- MODIS: previous_count: 0; last_count: 0; previous_frp_mw: 0; last_frp_mw: 0; count_trend: not enough data; frp_trend: not enough data
- VIIRS: previous_count: 1; last_count: 0; previous_frp_mw: 0.17; last_frp_mw: 0; count_trend: not enough data; frp_trend: not enough data

- Checked

## no-perimeter cq5

Which schools and hospitals are within 10 km of the LAC-228723 fire of 2026?

- measured_from: incident point
- places: 50
  - name: YUCCA ELEMENTARY; type: School; distance_km: 0.566
  - name: R. REX PARRIS HIGH; type: School; distance_km: 0.89
  - name: PALMDALE REGIONAL MEDICAL CENTER; type: Hospital; distance_km: 1.423
  - name: PALMDALE LEARNING PLAZA; type: School; distance_km: 1.512
  - name: PALMDALE UNITED METHODIST PRESCHOOL-KINDERGARTEN; type: School; distance_km: 1.784
  - name: PALM TREE ELEMENTARY; type: School; distance_km: 1.792
  - name: GUIDANCE CHARTER; type: School; distance_km: 2.089
  - name: OCOTILLO ELEMENTARY; type: School; distance_km: 2.295
  - name: JUNIPER INTERMEDIATE; type: School; distance_km: 2.306
  - name: DOS CAMINOS; type: School; distance_km: 2.317
  - name: PALMDALE DISCOVERY CENTER; type: School; distance_km: 2.455
  - name: SUMMERWIND ELEMENTARY; type: School; distance_km: 2.757
  - name: TUMBLEWEED ELEMENTARY; type: School; distance_km: 2.771
  - name: DAVID G. MILLEN INTERMEDIATE; type: School; distance_km: 2.881
  - name: TAMARISK; type: School; distance_km: 3.176
  - name: PALMDALE AEROSPACE ACADEMY; type: School; distance_km: 3.679
  - name: PHOENIX HIGH COMMUNITY DAY; type: School; distance_km: 3.823
  - name: ANTELOPE VALLEY ROP; type: School; distance_km: 3.922
  - name: PALMDALE HIGH; type: School; distance_km: 4.001
  - name: HIGHLAND HIGH; type: School; distance_km: 4.267
  - name: COTTONWOOD ELEMENTARY; type: School; distance_km: 4.705
  - name: DESERT ROSE ELEMENTARY; type: School; distance_km: 4.996
  - name: ANAVERDE HILLS; type: School; distance_km: 5.245
  - name: CROSSWIND COMM CHURCH-ADVENTURELAND PRESCHOOL; type: School; distance_km: 5.465
  - name: MANZANITA ELEMENTARY; type: School; distance_km: 5.611
  - name: CACTUS MIDDLE; type: School; distance_km: 5.895
  - name: INNOVATIONS ACADEMY OF PALMDALE; type: School; distance_km: 5.93
  - name: JOSHUA HILLS ELEMENTARY; type: School; distance_km: 6.291
  - name: DESERT WILLOW INTERMEDIATE; type: School; distance_km: 6.357
  - name: ESPERANZA ELEMENTARY; type: School; distance_km: 6.922
  - name: OAK TREE COMMUNITY DAY; type: School; distance_km: 6.96
  - name: DESERT MONTESSORI ACADEMY; type: School; distance_km: 7.43
  - name: MESQUITE ELEMENTARY; type: School; distance_km: 7.468
  - name: BARREL SPRINGS ELEMENTARY; type: School; distance_km: 7.56
  - name: RANCHO VISTA ELEMENTARY; type: School; distance_km: 8.254
  - name: HILLVIEW MIDDLE; type: School; distance_km: 8.256
  - name: CIMARRON ELEMENTARY; type: School; distance_km: 8.353
  - name: PARACLETE HIGH SCHOOL; type: School; distance_km: 8.457
  - name: CHAPARRAL ELEMENTARY; type: School; distance_km: 8.663
  - name: STANZA INTERNATIONAL ACADEMY; type: School; distance_km: 8.704
  - name: STANZA INTERNATIONAL ACADEMY; type: School; distance_km: 8.704
  - name: YELLEN LEARNING CENTER; type: School; distance_km: 8.891
  - name: VALLEY VIEW ELEMENTARY; type: School; distance_km: 9.157
  - name: BUENA VISTA ELEMENTARY; type: School; distance_km: 9.191
  - name: JACK NORTHROP ELEMENTARY; type: School; distance_km: 9.554
  - name: NEW VISTA MIDDLE; type: School; distance_km: 9.675
  - name: EARLY CHILDHOOD EDUCATION; type: School; distance_km: 9.689
  - name: FULTON AND ALSBURY ACADEMY OF ARTS AND ENGINEERING; type: School; distance_km: 9.707
  - name: GREGG ANDERSON ACADEMY; type: School; distance_km: 9.753
  - name: ANTELOPE VALLEY LEARNING ACADEMY; type: School; distance_km: 9.905

- Checked - Duplicate: STANZA INTERNATIONAL ACADEMY; type: School; distance_km: 8.704

## no-perimeter cq8

Which fire stations are within 10 km of the LAC-228723 fire of 2026?

- measured_from: incident point
- places: 8
  - name: LOS ANGELES COUNTY FIRE DEPARTMENT STATION 37; type: FireStation; distance_km: 1.748
  - name: LOS ANGELES COUNTY FIRE DEPARTMENT STATION 24; type: FireStation; distance_km: 2.416
  - name: LOS ANGELES COUNTY FIRE DEPARTMENT STATION 131; type: FireStation; distance_km: 5.465
  - name: UNITED STATES AIR FORCE PLANT 42 FIRE DEPARTMENT STATION 1 - HEADQUARTERS; type: FireStation; distance_km: 5.947
  - name: UNITED STATES AIR FORCE PLANT 42 FIRE DEPARTMENT STATION 2; type: FireStation; distance_km: 6.393
  - name: LOS ANGELES COUNTY FIRE DEPARTMENT STATION 129; type: FireStation; distance_km: 6.839
  - name: LOS ANGELES COUNTY FIRE DEPARTMENT STATION 135; type: FireStation; distance_km: 9.85
  - name: LOS ANGELES COUNTY FIRE DEPARTMENT STATION 134; type: FireStation; distance_km: 9.928

- Checked

## Distance check by hand (map tool)

From the LAC-228723 incident point (34.587115, -118.129723) to LA County fire stations. Pass: within 100 m.

| Station | Expected km | Map tool km | Difference |
|---|---|---|---|
| 37 | 1.748 | 1.75 | 2 m |
| 24 | 2.416 | 2.41 | 6 m |
| 131 | 5.465 | 5.46 | 5 m |
| 129 | 6.839 | 6.80 | 39 m |
| 135 | 9.850 | 9.86 | 10 m |

All five pass.
