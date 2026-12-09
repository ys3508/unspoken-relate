# Sensor & Hardware Inventory

Date: 2026-12-09. This is the second of three separate inventories. It lists sensor classes that a future deployment *could* use and what each can physically measure.

**Appearing in this file is not evidence that a sensor works for monitoring older adults at home.** Evidence lives in `data-inventory.md`, and only where a real dataset from real homes exists. Each row below points to that evidence, or says there is none. No device here has been bought, tested or selected by this project. Device names are the ones documented in the cited datasets; they are examples, not recommendations, and their vendor specifications were not independently checked.

## 1. How to read the evidence column

| Level | Meaning |
|---|---|
| E3 | Used in a real-home study of older adults that we have opened, with data files inspected |
| E2 | Used in a real-home study of older adults described in a paper or programme page we read, files not available to us |
| E1 | Public data exists only from laboratories or from young or healthy volunteers |
| E0 | No dataset found |

## 2. Ambient sensors (nothing worn, nothing pressed)

| Sensor class | Raw signal | Can be derived | Cannot be known from it | Devices documented in a dataset | Evidence | Notes |
|---|---|---|---|---|---|---|
| Passive infrared motion (PIR) | Binary motion event with a timestamp, per sensor location | Room-level presence, transitions between rooms, activity counts by time of day, night-time bathroom visits, time out of home when combined with a door sensor | Who moved. Posture. What the person was doing. Anything while the person is still | Develco Motion Sensor Mini (TIHM); Insteon Motion Sensor II, one in the living room (MAISON-LLF); ceiling PIR with a lens narrowed to about one metre, and wide "area" sensors (CASAS) | E3: TIHM, MAISON-LLF, CASAS free-living, Smart Home four-country set | TIHM states the data covers the whole household including carers and visitors. Second-level timestamps in TIHM |
| Magnetic door or contact | Open and close events | Entry and exit, fridge and cupboard use, medication cabinet access | Who opened it. Whether anything was taken or eaten | Develco Window Sensor (TIHM: front door, back door, fridge door); magnetic door sensors (CASAS) | E3: TIHM, CASAS | Cheap and reliable; meaning depends entirely on placement |
| Under-mattress sleep mat | Per-minute state while in bed | Time in bed, sleep stages as estimated by the vendor, heart rate and respiratory rate in bed, snoring, bed exits | Sleep outside the bed. Accuracy of staging in older adults or in dementia. Which person, in a shared bed | Withings Sleep Analyzer (TIHM); Withings Sleep (MAISON-LLF) | E3: TIHM (17 of 56 participants), MAISON-LLF | Output is the vendor's algorithm, not a raw signal. TIHM gives one row per minute in bed |
| Ambient temperature | Periodic temperature reading | Heating use, cold home, cooking as a side effect | Anything about the person directly | Ambient temperature sensors in four CASAS homes (record 17180309) | E3 for presence in data; no outcome linked | |
| Smart plug or appliance power | Power draw over time | Kettle, cooker, television use and timing | Who used it; whether a meal was eaten | A power reading appears in the CASAS scripted apartment data (noted in this repository's release screen documentation) | E1: lab apartment only | Not present in TIHM or MAISON-LLF |
| Radar (mmWave, UWB, Doppler) | Range, velocity and micro-motion returns | In principle: presence without motion, posture, falls, gait, breathing and heart rate at rest | Identity in a shared room without extra processing. Performance through walls and furniture varies | 5.8 GHz FMCW (Glasgow); 24 GHz continuous-wave (Erlangen); 60 GHz FMCW modules of the TI IWR6843 family (Chirp, Extremadura, Ottawa, Ostrava); 4.3 GHz UWB (TU Delft); UWB (APNIWAVE). See `data-inventory.md` Section C | **E1** for all open datasets: laboratories, test rooms, scripted actions, simulated falls. **E2** for one real-home study of 28 older adults whose data has no download route. No E3. Public radar datasets must not be read as evidence about older adults at home | A hardware-roadmap item. Listed here because it could be deployed, not because it has been shown to work in this setting |
| Camera, depth camera, microphone | Images, depth maps, audio | Much more than any other class | n/a | none | Out of scope | Unspoken is defined as camera-free. Listed only to record the exclusion |

## 3. Devices the person must use (active measurement)

| Sensor class | Raw signal | Can be derived | Cannot be known from it | Devices documented in a dataset | Evidence | Notes |
|---|---|---|---|---|---|---|
| Blood-pressure cuff | Systolic, diastolic, pulse at the moment of use | Trend, excursions | Anything between measurements. Whether the cuff was applied correctly | iHealth Clear wireless monitor (TIHM) | E3: TIHM, typically one reading a day | The measurement is itself the trigger for TIHM's blood-pressure alerts |
| Pulse oximeter | Pulse rate (and SpO2, not released in TIHM) | Resting heart rate trend | Continuous rhythm | iHealth Air (TIHM) | E3: TIHM | |
| Thermometer | Temperature at the moment of use | Fever screening | Core temperature with certainty | Withings temporal thermometer (TIHM), stated range 35–43.2 °C | E3: TIHM | The public file contains values down to 32.1 °C, outside the stated range, so artefacts are present |
| Body-composition scale | Weight; bio-impedance estimates of body water and muscle mass | Weight trend; hydration estimate | Whether the person or someone else stood on it | iHealth Core (TIHM) | E3: TIHM | Body-water estimates come from the vendor's model |

Active devices measure only when used. In TIHM, 77% of patient-days with activity data also have a physiology reading. Missingness is behaviour, not noise: who stops measuring, and when, is itself information and a source of bias.

## 4. Wearables and phones

| Sensor class | Raw signal | Can be derived | Cannot be known from it | Devices documented in a dataset | Evidence | Notes |
|---|---|---|---|---|---|---|
| Wrist accelerometer | Three-axis acceleration | Activity volume, rest-activity rhythm, step counts, movement events | Anything while the watch is charging or not worn | Mobvoi TicWatch Pro, acceleration every second (MAISON-LLF) | E3: MAISON-LLF, daily features only in the open version | The watch needed about 1.5 hours of charging every 12 hours |
| Wrist optical heart rate | Heart rate samples | Daily minimum, mean, maximum | Rhythm; accuracy during movement | Same watch, every 30 minutes (MAISON-LLF) | E3: MAISON-LLF | Median 10 hours per day with any heart-rate sample in the open file |
| Phone GPS with geofence | Position when outside the home | Time out of home, distance travelled | Indoor location. Anything if the phone stays behind | Motorola Moto G7 (MAISON-LLF) | E3: MAISON-LLF | 674 of 1,008 days have no position samples |
| Pendant or button | Press event | Explicit call for help | Need that is not voiced | none | Out of scope | Unspoken exists for the cases where nobody presses |

## 5. Not sensors, but needed for any deployment

| Item | Why it matters | Evidence |
|---|---|---|
| Hub, clock and time zone | Channels can only be aligned if they share a clock. TIHM timestamps carry no time-zone marker | TIHM file |
| Outage and battery log | Without it a dead sensor looks like a quiet day. TIHM's activity stream stops across all homes for about a day in mid-June 2019 | TIHM file and paper |
| Placement record | A PIR sensor in a hallway and one in a lounge are different instruments | TIHM file: 8 location names; 46 of 56 homes have all eight |
| Occupancy record | Ambient sensors measure a household | TIHM paper |

## 6. What this inventory is for

It defines the *measurable* side of any future graph model: device → channel → reading. It does not define outcomes. A sensor enters a study only when a row in `data-inventory.md` provides real-home data for it, or when a prospective study in `prospective-data-inventory.md` is approved to collect it.
