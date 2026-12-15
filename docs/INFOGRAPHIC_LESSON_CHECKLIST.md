# Infographic and lesson checklist

Updated: 14 December 2026. Shared production checklist for lesson content,
component infographics, and authored assessments.

## Scope and counting

The source inventory contains 545 content-bearing entries: 523 leaves and 22
parents. Course durations overlap. These are source entries, **not 545 distinct
Rahbar lessons**. The earlier 260-package estimate remains provisional.
Consolidate entries by learning objective and evidence, retaining each source link.

An infographic package includes its views and rotation frames; 48 frames are one
package. A package can support several lessons, and a lesson can use several
packages. Mark nonvisual objectives explicitly. A partial lesson does not complete
an entire source topic containing other concepts.

## Production sequence

Complete one lesson and its infographic before moving to the next. Prepare MCQs,
answer keys, explanations, viva prompts, expected key points and source references
alongside each lesson.

For each pair:

- [ ] Resolve learning objectives and overlapping source entries.
- [ ] Record cleaned-corpus evidence, excerpts, source hashes and mapping limitations.
- [ ] Inspect real reference images and the retained relay demo.
- [ ] Model one exterior/cutaway pair, inspect it and correct it before rendering rotations.
- [ ] Verify geometry, clipping, visibility and SVG-to-image registration for all frames.
- [ ] Author Urdu-English narration with valid visual targets and prepare its audio.
- [ ] Author MCQs and viva prompts with keys/rubrics.
- [ ] Validate and publish the immutable lesson/media bundle to the database catalog.
- [ ] Verify served media, playback and persisted lesson position; record any remaining review limits.
- [ ] Commit the pair, update this checklist, push and open a PR.
- [ ] Only then begin the next pair.

**Done rule:** every item needs its infographic, lesson and assessment content.
The lesson/media must be synced to the database catalog and checked through the
application before committing and updating this checklist to mark content
production done. A local bundle alone is not done.

## Pair status

| Pair | Infographic | Lesson | Assessments | Publication / delivery |
|---|---|---|---|---|
| Relay operation (baseline) | Existing exterior/cutaway/rotation reference | Existing seven-segment lesson | Existing preview | Already published |
| Fuse protection and operation | 24 exterior + 24 cutaway frames; pixel registration and visual review passed | Six sourced Urdu-English segments; narration prepared and transcribed for a content check | Three MCQs + two viva prompts, keys/rubrics authored | Content done; synced to DB and live playback checked; committed and pushed (`a6befe4`); [PR #19](https://github.com/HunainAshraf4989/Rahbar/pull/19) |
| Battery construction | 12 exterior + 12 cutaway frames; Chrome registration and contact-sheet review passed | Seven sourced Urdu-English segments; narration generated and checked by transcription | Four MCQs + two viva prompts, keys/rubrics authored | Content done. Published and verified through the app in [PR #19](https://github.com/HunainAshraf4989/Rahbar/pull/19) (`aa8d3ae`). |
| Five-pin changeover relay (unscheduled) | Legacy flat asset; not accepted as the component render | Legacy draft only | Not authored | Not scheduled |

## Battery evidence and verification

The app served all 24 images and 24 overlays from publication
`b66869ec-5126-4271-a4be-fe4780244a1f` byte-for-byte. All seven narration
segments streamed and the saved progress reached revision seven.

See the [release record](../content/battery/release.json),
[lesson and assessment content](../content/battery/README.md),
[source mapping](../content/battery/provenance.json) and
[visual review](../asset_gen/out/components/battery_lead_acid/visual_review.json).

## Fuse evidence and verification

Publication: `3f040cdf-63ce-4509-80ef-ce2969d83330`. Six segments and all 96
image/overlay files were served through the application; all six narration
segments streamed and the saved database cursor reached revision six. The old
two-segment preview is hidden. See [release record](../content/fuse/release.json).

- [Lesson source and assessment handoff](../content/fuse/README.md)
- [Source excerpts and narration](../content/fuse/lesson-source.json)
- [Assessment questions and rubrics](../content/fuse/assessments.json)
- [Evidence IDs, hashes and mapping limitations](../content/fuse/provenance.json)
- [Infographic manifest](../asset_gen/out/components/fuse_blade_std/manifest.json)
- [Browser overlay checks](../asset_gen/out/components/fuse_blade_std/browser_validation.json)
- [Visual review](../asset_gen/out/components/fuse_blade_std/visual_review.json)

The illustrated fuse is unrated; no current-selection or repair procedure is
claimed. The source supports fuse-element operation, not manufacturer-specific
internal construction. Course1 T7.1 and the cleaned corpus currently carry
different curriculum unit IDs; the provenance records this discrepancy. The
published tutor binds source topics and the source-file hash without relabeling
the remote corpus.

Verified locally: all 48 overlays match the ID buffers in Chrome, both contact
sheets were visually inspected against the retained manufacturer reference,
eight lesson/bundle tests pass (the local-corpus test skips in the isolated checkout;
its four provenance assertions pass separately against the main checkout for all
relay, fuse and battery segments),
two catalog tests pass, and the web production build passes. Narration was checked
by automated transcription; this does not establish a native-speaker pronunciation
review. Source and asset review status remain draft.

## Workflow references

- [Component production procedure](../asset_gen/README.md)
- [Published lesson bundle format](../tools/LESSONS.md)
- [Retained infographic demo](../demo/infographic/build_demo.py)
- [Source curriculum snapshot](../reference/curriculum_source/README.md)

## Full source coverage register

These unchecked entries are an accounting list, not individual production jobs.
Before production, replace “Unresolved” with canonical lesson/package IDs or an
explicit no-visual/exclusion decision and reason. Parent entries require a decision
on whether their content adds a distinct overview; do not silently discard them.
A source can be marked covered only when all its mapped lesson objectives are done.

| Covered | Source ID | Original title | Kind | Canonical lesson / package |
|---|---|---|---|---|
| [ ] | `course1:all:theory:T1.1` | Introduction to hand tools and their use | Leaf | Unresolved |
| [ ] | `course1:all:theory:T1.2` | Measuring Introductions | Leaf | Unresolved |
| [ ] | `course1:all:theory:T1.3` | Safety Precautions | Leaf | Unresolved |
| [ ] | `course1:all:theory:T1.4` | Basic electricity | Leaf | Unresolved |
| [ ] | `course1:all:theory:T2.1` | Filing | Leaf | Unresolved |
| [ ] | `course1:all:theory:T2.2` | Drilling | Leaf | Unresolved |
| [ ] | `course1:all:theory:T2.3` | Sawing | Leaf | Unresolved |
| [ ] | `course1:all:theory:T2.4` | Fitting | Leaf | Unresolved |
| [ ] | `course1:all:theory:T3.1` | Purpose of Battery(Theory) | Leaf | Unresolved |
| [ ] | `course1:all:theory:T3.2` | Principle of Battery(Theory) | Leaf | Unresolved |
| [ ] | `course1:all:theory:T3.3` | Function of Battery(Theory) | Leaf | Unresolved |
| [ ] | `course1:all:theory:T3.4` | Construction of Battery(Theory) | Leaf | Unresolved |
| [ ] | `course1:all:theory:T4.1` | Purpose of Starting System(Theory) | Leaf | Unresolved |
| [ ] | `course1:all:theory:T4.2` | Principle of Starting System(Theory) | Leaf | Unresolved |
| [ ] | `course1:all:theory:T4.3` | Function of Starting System(Theory) | Leaf | Unresolved |
| [ ] | `course1:all:theory:T4.4` | Construction of Starting System (Theory) | Leaf | Unresolved |
| [ ] | `course1:all:theory:T5.1` | Purpose of Charging System (Theory) | Leaf | Unresolved |
| [ ] | `course1:all:theory:T5.2` | Principle of Charging System (Theory) | Leaf | Unresolved |
| [ ] | `course1:all:theory:T5.3` | Function of Charging System (Theory) | Leaf | Unresolved |
| [ ] | `course1:all:theory:T5.4` | Construction of Charging System (Theory) | Leaf | Unresolved |
| [ ] | `course1:all:theory:T6.1` | Purpose of Ignition System (Theory) | Leaf | Unresolved |
| [ ] | `course1:all:theory:T6.2` | Principle of Ignition System (Theory) | Leaf | Unresolved |
| [ ] | `course1:all:theory:T6.3` | Function of Ignition System (Theory) | Leaf | Unresolved |
| [ ] | `course1:all:theory:T6.4` | Construction of Ignition System (Theory) | Leaf | Unresolved |
| [ ] | `course1:all:theory:T6.5` | Types of Ignition System (Theory) | Leaf | Unresolved |
| [ ] | `course1:all:theory:T7.1` | Function and Construction of Various Lights, switches, and fuses(Theory) | Leaf | Partial: fuse-introduction / fuse_blade_std; remaining lights/switches objectives unresolved |
| [ ] | `course1:all:theory:T7.2` | Horn, Wiper(Theory) | Leaf | Unresolved |
| [ ] | `course1:all:theory:T7.3` | Instrument panel lights and gauges(Theory) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P1.1` | Filing | Leaf | Unresolved |
| [ ] | `course1:all:practical:P1.2` | Marking(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P1.3` | Sawing | Leaf | Unresolved |
| [ ] | `course1:all:practical:P1.4` | Drilling | Leaf | Unresolved |
| [ ] | `course1:all:practical:P1.5` | Threading(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P2.1` | Steel foot rule(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P2.2` | Vernier caliper(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P2.3` | Micrometer(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P2.4` | Dial gauge(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P2.5` | Feeler gauge(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P3.1` | Introduction to Fasteners and materials(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P3.2` | Demonstration with magnet Box(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P3.3` | Insulation removal, connecting wires tapping, sleeving, connecting thimbles(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P3.4` | Marking jumper wires and test lamp(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P3.5` | Use of AVO meter, Use of Ampere and voltmeters in series and parallel circuit, checking voltage drop(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P3.6` | Soldering Exercises: Fix Joint, eye Joint, and lap joint etc(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P4.1` | Cautions for battery service (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P4.2` | Preparation of Electrolyte(Battery) (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P4.3` | Checking Specific gravity(Battery)(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P4.4` | Battery charging(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P4.5` | Battery testing (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P4.6` | Analysis and troubleshooting of Battery (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P4.7` | Battery removing and replacing(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P4.8` | Care of Batteries in stock(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P4.9` | Making terminals of battery(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P4.10` | Dry batteries(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P5.1` | Trouble shooting of Starting System (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P5.2` | Specifications of Starting System (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P5.3` | Starting system circuit on vehicle (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P5.4` | Checking, removal and installation of Starting System (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P5.5` | Disassembly of Starting System (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P5.6` | Identification of parts of Starting System (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P5.7` | Complete checking and inspection of all of Starting System (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P5.8` | components according to workshop manual of Starting System (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P5.9` | Assembling of starting motor (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P5.10` | Performance tests of motor on test bench (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P6.1` | Trouble shooting of Charging system (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P6.2` | Specifications of Charging system (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P6.3` | Charging system checking on vehicle (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P6.4` | Fan belt adjusting of Charging system(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P6.5` | Dismantling alternator (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P6.6` | Parts identification of Charging system(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P6.7` | Complete inspection of parts of Charging system according to workshop manual (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P6.8` | Replacing carbon brush and bearing of Charging system (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P6.9` | Diode testing of Charging system (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P6.10` | Assembling Alternator of Charging system (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P6.11` | Double unit voltage Regulator of Charging system (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P6.12` | Identifying connections and making circuits of Charging system (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P6.13` | Installing IC regulators (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P7.1` | Trouble shooting of Ignition System (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P7.2` | Spark test, inspection of high tension leads of Ignition System (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P7.3` | Spark plug fouling study (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P7.4` | Ignition coil checking (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P7.5` | Ignition circuit checking (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P7.6` | C.B Point replacing and gap adjusting (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P7.7` | Setting Ignition timing of Ignition System (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P7.8` | Checking air gap and pick up coil (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P7.9` | Dismantling, checking and fitting distributor (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P7.10` | Fitting C.B point and condenser and starting coil on motorcycle (Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.1` | Reading wiring diagrams(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.2` | Making thimble connectors(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.3` | Color codes of Wiring Circuits on Wiring Board(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.4` | Head lamp circuit with relay(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.5` | Aiming headlights(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.6` | Parking brake circuit(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.7` | Hazard warning circuit(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.8` | Indicator circuit(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.9` | Brake light circuit(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.10` | Reverse gear light circuits(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.11` | Door and roof light circuit(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.12` | Horn circuit and adjustment(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.13` | Fuel gauge circuit(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.14` | Oil pressure light circuit(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.15` | Trunk and hood light(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.16` | Temperature gauge circuit(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.17` | Brake fluid level light circuit(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.18` | Power window circuit(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.19` | Wind shield and wiper motor circuit(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.20` | Electric Fan circuit(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.21` | Glow plug circuit(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.22` | Electrical shut off valve circuit(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.23` | Radio and speaker circuit(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P8.24` | Car air conditioning and heating system wiring(Practical) | Leaf | Unresolved |
| [ ] | `course1:all:practical:P9.1` | Work ethics (Practical) | Leaf | Unresolved |
| [ ] | `course2:all:theory:1.1` | Safety Precautions general and auto electrician shop Firefighting, First aid, Environmental protection, Reasons for workshop accidents Possible causes of accidents in workshop and their safety precautions | Leaf | Unresolved |
| [ ] | `course2:all:theory:1.2` | Introduction to hand tools & equipment used in auto electrician | Leaf | Unresolved |
| [ ] | `course2:all:theory:1.3` | Measuring tools (vernier caliper, feeler gauge) | Leaf | Unresolved |
| [ ] | `course2:all:theory:1.4` | Introduction to Auto motive four stroke engine | Leaf | Unresolved |
| [ ] | `course2:all:theory:1.5` | Basic electricity. (Atomic structure of matter and electricity) | Leaf | Unresolved |
| [ ] | `course2:all:theory:1.6` | Conductor, insulator, semi conductor | Leaf | Unresolved |
| [ ] | `course2:all:theory:1.7` | Current, voltage and resistance | Leaf | Unresolved |
| [ ] | `course2:all:theory:1.8` | Ohm's law | Leaf | Unresolved |
| [ ] | `course2:all:theory:1.9` | Symbols used in electrical wiring | Leaf | Unresolved |
| [ ] | `course2:all:theory:1.10` | Series and parallel circuits | Leaf | Unresolved |
| [ ] | `course2:all:theory:1.11` | Electric circuit problems | Leaf | Unresolved |
| [ ] | `course2:all:theory:1.12` | Magnet, magnetism and electromagnet | Leaf | Unresolved |
| [ ] | `course2:all:theory:1.13` | Relays, solenoid, printed, circuits, circuit breaker, fuse, types of bulb, terminals and switches. | Leaf | Unresolved |
| [ ] | `course2:all:theory:1.14` | Diodes and transistors | Leaf | Unresolved |
| [ ] | `course2:all:theory:1.15` | PNP & NPN type semiconductor's | Leaf | Unresolved |
| [ ] | `course2:all:theory:1.16` | Thermistor | Leaf | Unresolved |
| [ ] | `course2:all:theory:1.17` | Logic Gates | Leaf | Unresolved |
| [ ] | `course2:all:theory:1.18` | Sensors and actuators | Leaf | Unresolved |
| [ ] | `course2:all:theory:1.19` | Purpose, Construction and types of battery | Leaf | Partial coverage by `battery-construction` / `battery_lead_acid`. Purpose and types remain open. |
| [ ] | `course2:all:theory:1.20` | Charging and discharging of battery | Leaf | Unresolved |
| [ ] | `course2:all:theory:1.21` | Battery rating | Leaf | Unresolved |
| [ ] | `course2:all:theory:2.1` | Describe the Purpose, Principle and Construction of starter motor | Leaf | Unresolved |
| [ ] | `course2:all:theory:2.2` | Operation of solenoid switch and motor | Leaf | Unresolved |
| [ ] | `course2:all:theory:2.3` | Neutral safety switch | Leaf | Unresolved |
| [ ] | `course2:all:theory:3.1` | Purpose, circuit diagram and Function of Charging Systems | Leaf | Unresolved |
| [ ] | `course2:all:theory:3.2` | Function, construction and operation of alternator | Leaf | Unresolved |
| [ ] | `course2:all:theory:3.3` | Construction and operation of double point voltage regulator | Leaf | Unresolved |
| [ ] | `course2:all:theory:3.4` | Electronic regulators | Leaf | Unresolved |
| [ ] | `course2:all:theory:4.1` | Purpose & types of ignition system | Leaf | Unresolved |
| [ ] | `course2:all:theory:4.2` | Construction of conventional ignition system | Leaf | Unresolved |
| [ ] | `course2:all:theory:4.3` | Ignition switch, Ignition coil, Distributor, Spark plug and its types | Leaf | Unresolved |
| [ ] | `course2:all:theory:4.4` | Capacitor discharge ignition | Leaf | Unresolved |
| [ ] | `course2:all:theory:4.5` | Pickup coil type ignition | Leaf | Unresolved |
| [ ] | `course2:all:theory:4.6` | Multiple coil and distribute less ignition | Leaf | Unresolved |
| [ ] | `course2:all:theory:4.7` | Firing order | Leaf | Unresolved |
| [ ] | `course2:all:theory:4.8` | Ignition timing | Leaf | Unresolved |
| [ ] | `course2:all:theory:5.1` | Purpose and construction of Horn circuit, Head lamps circuit, other lights | Leaf | Unresolved |
| [ ] | `course2:all:theory:5.2` | Wind shield wipers/washers circuit | Leaf | Unresolved |
| [ ] | `course2:all:theory:5.3` | Power windows | Leaf | Unresolved |
| [ ] | `course2:all:theory:5.4` | Electric power steering | Leaf | Unresolved |
| [ ] | `course2:all:theory:5.5` | Instrument panel gauges, meters, indicators | Leaf | Unresolved |
| [ ] | `course2:all:theory:5.6` | Introduction to EFI system components (Sensors, ECM & Actuators) | Leaf | Unresolved |
| [ ] | `course2:all:theory:5.7` | Introduction to electronic engine controls | Leaf | Unresolved |
| [ ] | `course2:all:theory:6.1` | Ventilating, Heating, Dehumidifying and Defrosting function of vehicle | Leaf | Unresolved |
| [ ] | `course2:all:theory:6.2` | Components & the working principle of Air conditioner(AC) | Leaf | Unresolved |
| [ ] | `course2:all:theory:6.3` | Working of thermostats switch & Compressor clutch of AC | Leaf | Unresolved |
| [ ] | `course2:all:theory:6.4` | Gas charging of compressor | Leaf | Unresolved |
| [ ] | `course2:all:theory:6.5` | Automatic temperature control | Leaf | Unresolved |
| [ ] | `course2:all:theory:6.6` | Trouble shooting its possible causes and their remedies of Heating system | Leaf | Unresolved |
| [ ] | `course2:all:theory:6.7` | Trouble shooting its possible causes and their remedies of Air conditioner | Leaf | Unresolved |
| [ ] | `course2:all:theory:7.1` | Introduction to hybrid and electric vehicles | Leaf | Unresolved |
| [ ] | `course2:all:theory:7.2` | Types of Hybrid systems | Leaf | Unresolved |
| [ ] | `course2:all:theory:7.3` | Degree of hybridization | Leaf | Unresolved |
| [ ] | `course2:all:theory:7.4` | Charging system & Hybrid vehicle drive train | Leaf | Unresolved |
| [ ] | `course2:all:theory:7.5` | Plug in hybrid and electric vehicles | Leaf | Unresolved |
| [ ] | `course2:all:theory:7.6` | EURO emission standards | Leaf | Unresolved |
| [ ] | `course2:all:practical:P1.1` | Use of fire extinguisher | Leaf | Unresolved |
| [ ] | `course2:all:practical:P1.2` | Measurement with vernier caliper | Leaf | Unresolved |
| [ ] | `course2:all:practical:P1.3` | Measurement with wire gauge | Leaf | Unresolved |
| [ ] | `course2:all:practical:P1.4` | Soldering (eye joint, lap joint, T Joint) | Leaf | Unresolved |
| [ ] | `course2:all:practical:P1.5` | Use of Multimeter | Leaf | Unresolved |
| [ ] | `course2:all:practical:P1.6` | Crimp connecting | Leaf | Unresolved |
| [ ] | `course2:all:practical:P1.7` | Making test lamp | Leaf | Unresolved |
| [ ] | `course2:all:practical:P1.8` | Studying characteristics of magnets | Leaf | Unresolved |
| [ ] | `course2:all:practical:P1.9` | Interpret wiring diagram and color coding | Leaf | Unresolved |
| [ ] | `course2:all:practical:P1.10` | Making Series and parallel circuits | Leaf | Unresolved |
| [ ] | `course2:all:practical:P1.11` | Check fuse, switch, diode, and transistor | Leaf | Unresolved |
| [ ] | `course2:all:practical:P1.12` | Prepare full wave rectifier | Leaf | Unresolved |
| [ ] | `course2:all:practical:P1.13` | Make Different Logic gate circuits | Leaf | Unresolved |
| [ ] | `course2:all:practical:P1.14` | Checking different ICs | Leaf | Unresolved |
| [ ] | `course2:all:practical:P1.15` | Identify parts of four stroke engine Identification of battery parts | Leaf | Unresolved |
| [ ] | `course2:all:practical:P1.16` | Cleaning and topping up | Leaf | Unresolved |
| [ ] | `course2:all:practical:P1.17` | Checking specific gravity | Leaf | Unresolved |
| [ ] | `course2:all:practical:P1.18` | Battery charging | Leaf | Unresolved |
| [ ] | `course2:all:practical:P1.19` | Preparation of electrolyte | Leaf | Unresolved |
| [ ] | `course2:all:practical:P1.20` | Light load test | Leaf | Unresolved |
| [ ] | `course2:all:practical:P1.21` | Trouble shooting (under charging & overcharging) | Leaf | Unresolved |
| [ ] | `course2:all:practical:P2.1` | Wiring up starting circuit | Leaf | Unresolved |
| [ ] | `course2:all:practical:P2.2` | Dismantling, checking of starter motor | Leaf | Unresolved |
| [ ] | `course2:all:practical:P2.3` | Starter motor components, assembling, performance checking | Leaf | Unresolved |
| [ ] | `course2:all:practical:P2.4` | Trouble shooting their possible causes and remedies of starting system | Leaf | Unresolved |
| [ ] | `course2:all:practical:P3.1` | Wiring up Charging circuit on wiring board | Leaf | Unresolved |
| [ ] | `course2:all:practical:P3.2` | Charging system inspection & diagnosing | Leaf | Unresolved |
| [ ] | `course2:all:practical:P3.3` | Adjusting alternator belt tension | Leaf | Unresolved |
| [ ] | `course2:all:practical:P3.4` | dismantling, checking and inspection, assembling, of Alternator | Leaf | Unresolved |
| [ ] | `course2:all:practical:P3.5` | Checking output of alternator | Leaf | Unresolved |
| [ ] | `course2:all:practical:P3.6` | Replacing carbon brush | Leaf | Unresolved |
| [ ] | `course2:all:practical:P3.7` | Trouble shooting their possible causes and remedies of charging system | Leaf | Unresolved |
| [ ] | `course2:all:practical:P4.1` | Wiring of conventional ignition system | Leaf | Unresolved |
| [ ] | `course2:all:practical:P4.2` | Replacing C.B points | Leaf | Unresolved |
| [ ] | `course2:all:practical:P4.3` | Setting ignition timing | Leaf | Unresolved |
| [ ] | `course2:all:practical:P4.4` | Use of timing light | Leaf | Unresolved |
| [ ] | `course2:all:practical:P4.5` | Checking of ignition system | Leaf | Unresolved |
| [ ] | `course2:all:practical:P4.6` | Components as ignition coil | Leaf | Unresolved |
| [ ] | `course2:all:practical:P4.7` | Condenser advance mechanism | Leaf | Unresolved |
| [ ] | `course2:all:practical:P4.8` | Servicing of spark plug | Leaf | Unresolved |
| [ ] | `course2:all:practical:P4.9` | Checking & wiring up CDI system components | Leaf | Unresolved |
| [ ] | `course2:all:practical:P4.10` | Trouble shooting their possible causes and remedies of ignition system | Leaf | Unresolved |
| [ ] | `course2:all:practical:P5.1` | Wiring up Head lamp circuit | Leaf | Unresolved |
| [ ] | `course2:all:practical:P5.2` | Replacing fuses, switches and blubs | Leaf | Unresolved |
| [ ] | `course2:all:practical:P5.3` | Head lamp aiming | Leaf | Unresolved |
| [ ] | `course2:all:practical:P5.4` | Wiring up Parking light circuit | Leaf | Unresolved |
| [ ] | `course2:all:practical:P5.5` | Wiring up Indicator circuit & Hazard warning circuit | Leaf | Unresolved |
| [ ] | `course2:all:practical:P5.6` | Wiring up Brake & backup light circuit | Leaf | Unresolved |
| [ ] | `course2:all:practical:P5.7` | Wiring up Door and roof light circuit | Leaf | Unresolved |
| [ ] | `course2:all:practical:P5.8` | Wiring up Horn circuit | Leaf | Unresolved |
| [ ] | `course2:all:practical:P5.9` | Wiring up wind shield wiper and washer circuit | Leaf | Unresolved |
| [ ] | `course2:all:practical:P5.10` | Glow plug circuit and checking | Leaf | Unresolved |
| [ ] | `course2:all:practical:P5.11` | Wiring up gauge circuits (Fuel, Temperature, oil pressure) | Leaf | Unresolved |
| [ ] | `course2:all:practical:P5.12` | Parts identification and finding resistance of EFI components | Leaf | Unresolved |
| [ ] | `course2:all:practical:P5.13` | Removing & refitting of different sensors & vales used in EFI system | Leaf | Unresolved |
| [ ] | `course2:all:practical:P5.14` | Dismantling, Servicing & Reassembling different sensors & valves of EFI System | Leaf | Unresolved |
| [ ] | `course2:all:practical:P5.15` | Removing, Servicing & refitting EFI fuel feed pump | Leaf | Unresolved |
| [ ] | `course2:all:practical:P5.16` | Fault diagnosing in EFI System of different vehicles | Leaf | Unresolved |
| [ ] | `course2:all:practical:P6.1` | Removing inspecting & installation of AC compressor | Leaf | Unresolved |
| [ ] | `course2:all:practical:P6.2` | Servicing of Air conditioner | Leaf | Unresolved |
| [ ] | `course2:all:practical:P6.3` | Gas charging of Air conditioner | Leaf | Unresolved |
| [ ] | `course2:all:practical:P6.4` | Servicing of Vehicle Heater | Leaf | Unresolved |
| [ ] | `course2:all:practical:P7.1` | Parts identification of hybrid vehicle | Leaf | Unresolved |
| [ ] | `course2:all:practical:P7.2` | Identification of hybrid vehicle electronic controls | Leaf | Unresolved |
| [ ] | `course2:all:practical:P7.3` | Parts identification of electric vehicle | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.1` | Safety precautions | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.2` | Use of PPEs | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.3` | Causes of fire and types of fire | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.4` | Firefighting techniques | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.5` | Occupational health and first aid | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.6` | Introduction of trade tools, Machinery & Equipment | Parent | Unresolved |
| [ ] | `course3:1:combined:1.6.1` | Different type of pliers and cutters | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.6.2` | Different types of screw drivers and wrenches | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.6.3` | Fasteners (Permanent and Temporary) | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.6.4` | Purpose and working of Fitting tools | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.6.5` | Multimeter | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.6.6` | Hydro meter | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.6.7` | Teco meter | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.6.8` | Oscilloscope | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.6.9` | Smoke tester | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.6.10` | Feeler gauge | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.6.11` | Spark plug cleaner | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.7` | Measuring and tools used in measuring | Parent | Unresolved |
| [ ] | `course3:1:combined:1.7.1` | Measuring tape | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.7.2` | Vertical venire | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.7.3` | Head light Aim tester | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.8` | Marking | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.9` | Cleaning tools | Parent | Unresolved |
| [ ] | `course3:1:combined:1.9.1` | Contact cleaner | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.9.2` | Rust remover | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.9.3` | Hot water treatment | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.9.4` | Carb cleaner | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.9.5` | Multipurpose lubricant | Leaf | Unresolved |
| [ ] | `course3:1:combined:1.10` | Fitting tools | Leaf | Unresolved |
| [ ] | `course3:1:combined:2.1` | Introduction to Internal combustion | Leaf | Unresolved |
| [ ] | `course3:1:combined:2.2` | Types of IC Engine | Leaf | Unresolved |
| [ ] | `course3:1:combined:2.3` | Major Parts and components of IC engine | Leaf | Unresolved |
| [ ] | `course3:1:combined:2.4` | Systems of engine | Leaf | Unresolved |
| [ ] | `course3:1:combined:2.5` | Difference between Spark ignition and Compression ignition engine | Leaf | Unresolved |
| [ ] | `course3:1:combined:3.1` | Application of electricity | Parent | Unresolved |
| [ ] | `course3:1:combined:3.1.1` | Atomic structure of matter and electricity | Leaf | Unresolved |
| [ ] | `course3:1:combined:3.1.2` | Conductor, insulator, semi conductor | Leaf | Unresolved |
| [ ] | `course3:1:combined:3.1.3` | Diodes and transistors | Leaf | Unresolved |
| [ ] | `course3:1:combined:3.1.4` | Current, voltage and resistance | Leaf | Unresolved |
| [ ] | `course3:1:combined:3.1.5` | Ohm's law | Leaf | Unresolved |
| [ ] | `course3:1:combined:3.1.6` | Magnet and magnetism | Leaf | Unresolved |
| [ ] | `course3:1:combined:3.1.7` | Left hand rule, electromagnet | Leaf | Unresolved |
| [ ] | `course3:1:combined:3.2` | Components of electrical circuits | Parent | Unresolved |
| [ ] | `course3:1:combined:3.2.1` | Resistances and their coding, Relays, solenoid, printed circuits, circuit breaker, fuse, types of bulb and lamps, timers, terminals and switches | Leaf | Unresolved |
| [ ] | `course3:1:combined:3.2.2` | Series and parallel circuits | Leaf | Unresolved |
| [ ] | `course3:1:combined:3.2.3` | Combined series & Parallel circuits and their characteristics | Leaf | Unresolved |
| [ ] | `course3:1:combined:3.2.4` | Ampere meter and volt meter in circuits | Leaf | Unresolved |
| [ ] | `course3:1:combined:3.3` | Integrated circuits, Capacitors, diodes, transistors | Leaf | Unresolved |
| [ ] | `course3:1:combined:3.4` | Interpretation of circuit diagram (EWD) | Leaf | Unresolved |
| [ ] | `course3:1:combined:3.5` | Instrument cluster gauges and meters | Leaf | Unresolved |
| [ ] | `course3:1:combined:4.1` | Purpose and types of battery | Leaf | Unresolved |
| [ ] | `course3:1:combined:4.2` | Construction and identification of battery parts | Leaf | Unresolved |
| [ ] | `course3:1:combined:4.3` | Electrolyte and its characteristics | Leaf | Unresolved |
| [ ] | `course3:1:combined:4.4` | Charging and discharging of battery | Leaf | Unresolved |
| [ ] | `course3:1:combined:4.5` | Battery rating | Leaf | Unresolved |
| [ ] | `course3:1:combined:4.6` | Usage of Battery charger (fast and slow charging) | Leaf | Unresolved |
| [ ] | `course3:1:combined:4.7` | Battery tester (reading magnet eye) | Leaf | Unresolved |
| [ ] | `course3:1:combined:4.8` | Use of jumper cables | Leaf | Unresolved |
| [ ] | `course3:1:combined:4.9` | Types of storage batteries | Parent | Unresolved |
| [ ] | `course3:1:combined:4.9.1` | Lead acid | Leaf | Unresolved |
| [ ] | `course3:1:combined:4.9.2` | Lithium ion | Leaf | Unresolved |
| [ ] | `course3:1:combined:4.9.3` | Nickel Cadmium | Leaf | Unresolved |
| [ ] | `course3:1:combined:4.9.4` | Nickel-Metal Hydride | Leaf | Unresolved |
| [ ] | `course3:1:combined:5.1` | Self-starter & its components | Parent | Unresolved |
| [ ] | `course3:1:combined:5.1.1` | Purpose and Principle of self-starter | Leaf | Unresolved |
| [ ] | `course3:1:combined:5.1.2` | Construction and Function of self-starter | Leaf | Unresolved |
| [ ] | `course3:1:combined:5.1.3` | Neutral safety switch | Leaf | Unresolved |
| [ ] | `course3:1:combined:5.1.4` | Remote switch | Leaf | Unresolved |
| [ ] | `course3:1:combined:5.1.5` | Applied brake start system | Leaf | Unresolved |
| [ ] | `course3:1:combined:6.1` | Purpose | Leaf | Unresolved |
| [ ] | `course3:1:combined:6.2` | Principal | Leaf | Unresolved |
| [ ] | `course3:1:combined:6.3` | Types of ignition systems | Parent | Unresolved |
| [ ] | `course3:1:combined:6.3.1` | Magneto ignition system | Leaf | Unresolved |
| [ ] | `course3:1:combined:6.3.2` | Capacitor discharge ignition | Leaf | Unresolved |
| [ ] | `course3:1:combined:6.3.3` | Mechanically timed ignition | Leaf | Unresolved |
| [ ] | `course3:1:combined:6.3.4` | Single coil and Multi coil ignition | Leaf | Unresolved |
| [ ] | `course3:1:combined:6.3.5` | Cross fire (Spark waste) ignition | Leaf | Unresolved |
| [ ] | `course3:1:combined:6.3.6` | Distributer type ignition system | Leaf | Unresolved |
| [ ] | `course3:1:combined:6.3.7` | Distributor less ignition | Leaf | Unresolved |
| [ ] | `course3:1:combined:6.3.8` | Electronic Ignition and digital electronic ignition system | Leaf | Unresolved |
| [ ] | `course3:1:combined:6.3.9` | High energy ignition | Leaf | Unresolved |
| [ ] | `course3:1:combined:6.3.10` | Hall effect ignition | Leaf | Unresolved |
| [ ] | `course3:1:combined:6.3.11` | Electronic Diesel fuel ignition (EDFI) | Leaf | Unresolved |
| [ ] | `course3:1:combined:6.4` | Construction and components of ignitions systems | Leaf | Unresolved |
| [ ] | `course3:1:combined:6.5` | Spark plug and its types | Leaf | Unresolved |
| [ ] | `course3:1:combined:6.6` | Glow plug and their function | Leaf | Unresolved |
| [ ] | `course3:1:combined:7.1` | Lines, lettering, dimensioning | Leaf | Unresolved |
| [ ] | `course3:1:combined:7.2` | Identification of Electrical symbols | Leaf | Unresolved |
| [ ] | `course3:1:combined:7.3` | Series and parallel and combined circuits | Leaf | Unresolved |
| [ ] | `course3:1:combined:7.4` | Drawing of radiator fan circuit of car | Leaf | Unresolved |
| [ ] | `course3:1:combined:7.5` | Drawing of wind screen wiper circuit of car | Leaf | Unresolved |
| [ ] | `course3:1:combined:7.6` | Drawing of Magnet ignition (Circuit completion) | Leaf | Unresolved |
| [ ] | `course3:1:combined:7.7` | Drawing of Battery coil ignition (Circuit completion) | Leaf | Unresolved |
| [ ] | `course3:1:combined:7.8` | Drawing of Horn circuit | Leaf | Unresolved |
| [ ] | `course3:1:combined:7.9` | Drawing of Head lamp and parking light circuit | Leaf | Unresolved |
| [ ] | `course3:1:combined:7.10` | Drawing of Indicator circuit | Leaf | Unresolved |
| [ ] | `course3:1:combined:7.11` | Drawing of Wiper motor circuit | Leaf | Unresolved |
| [ ] | `course3:1:combined:7.12` | Drawing of Door and roof light circuit | Leaf | Unresolved |
| [ ] | `course3:1:combined:7.13` | Drawing of Charging circuit (with electronic regulator) | Leaf | Unresolved |
| [ ] | `course3:1:combined:7.14` | Drawing of capacitor discharge ignition system of car | Leaf | Unresolved |
| [ ] | `course3:1:combined:7.15` | Reading circuit diagrams of different cars from manual | Leaf | Unresolved |
| [ ] | `course3:1:combined:8.1` | Simple addition, subtraction | Leaf | Unresolved |
| [ ] | `course3:1:combined:8.2` | Multiplication and division | Leaf | Unresolved |
| [ ] | `course3:1:combined:8.3` | Conversion of fraction to decimals | Leaf | Unresolved |
| [ ] | `course3:1:combined:8.4` | Percentage | Leaf | Unresolved |
| [ ] | `course3:1:combined:8.5` | Square and under root | Leaf | Unresolved |
| [ ] | `course3:1:combined:9.1` | Industrial tour | Leaf | Unresolved |
| [ ] | `course3:1:combined:10.1` | Functional English | Leaf | Unresolved |
| [ ] | `course3:1:combined:11.1` | Work Ethics | Leaf | Unresolved |
| [ ] | `course3:2:combined:1.1` | Charging Systems | Parent | Unresolved |
| [ ] | `course3:2:combined:1.1.1` | Purpose | Leaf | Unresolved |
| [ ] | `course3:2:combined:1.1.2` | Construction and operation of double point voltage regulator | Leaf | Unresolved |
| [ ] | `course3:2:combined:1.1.3` | Type of voltage regulator | Leaf | Unresolved |
| [ ] | `course3:2:combined:1.1.4` | Electronic regulators | Leaf | Unresolved |
| [ ] | `course3:2:combined:1.2` | Alternator | Parent | Unresolved |
| [ ] | `course3:2:combined:1.2.1` | Purpose and Principle of Alternator | Leaf | Unresolved |
| [ ] | `course3:2:combined:1.2.2` | Construction and Function of Alternator | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1` | Construction of circuits | Parent | Unresolved |
| [ ] | `course3:2:combined:2.1.1` | Horn circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.2` | Head lamps circuit, other lights | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.3` | Directional signal circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.4` | Roof light circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.5` | High low beam circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.6` | Wind shield wipers/washers circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.7` | Power windows circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.8` | Radiator fan circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.9` | Cigrate lighter circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.10` | Multimedia control circuits | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.11` | Sun roof circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.12` | Panoramic roof circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.13` | Auto light control circuits | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.14` | Indicator light circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.15` | Auto side view mirror close circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.16` | Fog light circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.17` | Parking light circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.18` | Electric power steering circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.19` | Electronic power steering column control circuit (tilt and telescopic) | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.20` | Electric seat adjustment circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.21` | Seat heating and ventilation circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.22` | Seat massager circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.23` | Service interval reset system | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.24` | Sun wiser light circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.25` | Soft top convertible circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.26` | Hard top convertible circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.27` | Door soft closing circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.28` | Electric trank lid open circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.29` | Electric fuel tank filling cap opener circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.30` | Heating and ventilating circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.31` | Defogger circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.32` | Side view mirror control circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.33` | Fuel system circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.1.34` | Engine fan circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:2.2` | Interpretation of signs and symbols of instrument panel indicators | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.1` | Purpose, construction and working of microprocessors and integrated circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.2` | EFI Components and their working (microprocessor, sensors and actuators) | Parent | Unresolved |
| [ ] | `course3:2:combined:3.2.1` | Oxygen sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.2.2` | Knock Sensor, variable valve lift (VVI) cam sensor (VVTI) actuator | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.2.3` | Manifold Absolute Pressure (MAP) Sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.2.4` | Mass Air Flow (MAF) sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.2.5` | Throttle Position (TP) sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.2.6` | Accelerator paddle position sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.2.7` | Body accelerator sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.2.8` | Lateral Acceleration sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.2.9` | Deceleration sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.2.10` | Cam position sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.2.11` | Crank Position sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.2.12` | Oil pressure sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.2.13` | Fuel level sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.2.14` | Fuel pump (primary & secondary) sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.2.15` | Fuel injectors (actuators) | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.2.16` | Electric Secondary air injection pump | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.2.17` | Coolant temperature sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.3` | Coolant level sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.4` | Electric coolant flow system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.5` | Electric coolant flow valve control (Thermostat) | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.6` | Electronic Engine suction fan | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.7` | Engine fan speed control module | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.8` | Braking system | Parent | Unresolved |
| [ ] | `course3:2:combined:3.8.1` | Brake fluid level sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.8.2` | Brake fluid pressure sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.8.3` | Brake paddle travel sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.8.4` | Brake booster vacuum sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.8.5` | Electronic brake force distribution system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.8.6` | Anti-lock brake (skidding) system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.8.7` | Senstronic brake control system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.8.8` | Electric wedge brake system (EWB) | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.8.9` | Electric Brake hold system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.8.10` | Electric brake force distribution (EBD) system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.8.11` | Brake assist (extra force apply) system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.8.12` | Regenerative brake system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.8.13` | Brake wear indication system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.9` | Catalytic convertor temperature sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.10` | Turbo boost pressure sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.11` | Intake Air Temperature (IAT) sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.12` | Rain sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.13` | Curb height control sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.14` | Wheel Speed Sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.15` | Fuel tank filling lock system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.16` | Keyless entry system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.17` | Keyless start (Push start) system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.18` | Basic of key programing | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.19` | Auto wiper system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.20` | Auto light system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.21` | Rear window power sunshade | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.22` | Overhead control panel | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.23` | Active distronic system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.24` | Interior illumination system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.25` | Night vision display system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.26` | Safety and security | Parent | Unresolved |
| [ ] | `course3:2:combined:3.26.1` | SRS air bag | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.26.2` | Electronic battery safety terminals | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.26.3` | Child lock system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.26.4` | Center locking system (Electric center locking, vacuum center locking) | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.26.5` | Navigation system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.26.6` | Electric lid (Bonnet & Trunk) and door operating system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.26.7` | Tyre pressure monitoring system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.26.8` | Radar system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.26.9` | Vehicle immobilizer system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.26.10` | Vehicle tracking system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.27` | Drive assist systems | Parent | Unresolved |
| [ ] | `course3:2:combined:3.27.1` | Auto start, stop system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.27.2` | Lane keeping assist system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.27.3` | Electric stability control system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.27.4` | Electric stability program system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.27.5` | Remote parking, auto parking system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.27.6` | Eco Idle drive system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.27.7` | Sports drive system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.27.8` | Active speed limit control system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.27.9` | Drive mode control system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.27.10` | Speed command system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.27.11` | Auto pilot system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.27.12` | Triptronic system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.27.13` | Active blind spot assist system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.27.14` | Active steering system in sleep mode | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.27.15` | Active lane change system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.27.16` | Active steering system in lane control | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.28` | Automatic transmission controls | Parent | Unresolved |
| [ ] | `course3:2:combined:3.28.1` | Traction control system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.28.2` | Dynamic drive control system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.28.3` | Adaptive dynamic drive control system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.28.4` | Cruise control system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.28.5` | Skid control system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.28.6` | Parktronic system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.28.7` | Electronic control of Manual transmission | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.28.8` | Automatic transmission system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.28.9` | CVT system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.28.10` | Dual clutch transmission system, Hydromantic transmission system, Transfer case system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.28.11` | 4x4 drives, X Drive electric control system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.29` | Suspension system | Parent | Unresolved |
| [ ] | `course3:2:combined:3.29.1` | Electronic drive mode (soft hard drive) controlled circuits in Suspension system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.29.2` | Pneumatic suspension system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.29.3` | Hydraulic suspension system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.29.4` | Dynamic stability control system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.30` | Hybrid vehicles | Parent | Unresolved |
| [ ] | `course3:2:combined:3.30.1` | Types of hybrid system | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.30.2` | Mild parallel hybrid | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.30.3` | Power-split or series-parallel hybrid | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.30.4` | Series hybrid | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.30.5` | Plug-in hybrid electric vehicle (PHEV) | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.31` | Introduction to alternative fuel and emission less vehicles | Parent | Unresolved |
| [ ] | `course3:2:combined:3.31.1` | Compressed Natural Gas (CNG) | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.31.2` | Liquefied Natural Gas (LNG) | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.31.3` | Hydrogen | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.31.4` | Ethanol Fuel | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.31.5` | Electric vehicles & Solar energy cars | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.32` | Usage of Diagnostic scanner | Parent | Unresolved |
| [ ] | `course3:2:combined:3.32.1` | Fault diagnosing and interpreting codes | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.32.2` | Electrical circuit checking and repairing | Leaf | Unresolved |
| [ ] | `course3:2:combined:3.32.3` | Trouble shooting of vehicle electrical system | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.1` | Cooling system | Parent | Unresolved |
| [ ] | `course3:2:combined:4.1.1` | Basic Function of HVAC system | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.1.2` | Components of cooling system | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.1.3` | AC cooling fan | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.1.4` | AC blower control regulator | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.1.5` | Flap control motor | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.1.6` | Condenser | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.1.7` | Expansion valve | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.1.8` | Evaporator coil | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.1.9` | Thermostat | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.1.10` | AC and heater circuits | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.1.11` | Construction and types of compressor | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.1.12` | Types of refrigerants | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.1.13` | Humidity sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.1.14` | Internal temperature sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.1.15` | Evaporator temperature sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.1.16` | Refrigerant temperature sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.1.17` | Refrigerant pressure sensor | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.1.18` | Air control flap motors | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.2` | Heating system | Parent | Unresolved |
| [ ] | `course3:2:combined:4.2.1` | Components of heating system | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.2.2` | Working of heating system | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.3` | Auto temperature control of vehicle | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.4` | Seat heating and cooling system | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.5` | Cool box (fridge) system | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.6` | Automatic climate control system | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.7` | Side view mirror heating system | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.8` | Wind screen and rear screen heating system | Leaf | Unresolved |
| [ ] | `course3:2:combined:4.9` | Steering heating system | Leaf | Unresolved |
| [ ] | `course3:2:combined:5.1` | Drawing of auto start system of car | Leaf | Unresolved |
| [ ] | `course3:2:combined:5.2` | Drawing of engine control unit of car | Leaf | Unresolved |
| [ ] | `course3:2:combined:5.3` | Drawing of security system of car | Leaf | Unresolved |
| [ ] | `course3:2:combined:5.4` | Completing car wiring diagram | Leaf | Unresolved |
| [ ] | `course3:2:combined:5.5` | Drawing of key type & keyless entry system of car | Leaf | Unresolved |
| [ ] | `course3:2:combined:5.6` | Drawing of auto door lock system of car | Leaf | Unresolved |
| [ ] | `course3:2:combined:5.7` | Drawing of Anti-lock braking circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:5.8` | Drawing of Air conditioning circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:6.1` | Area and circumference of circle, triangle, square, rectangle, trapezium and compound shapes | Leaf | Unresolved |
| [ ] | `course3:2:combined:6.2` | Ohm's Law, drop voltage in Series and parallel circuit | Leaf | Unresolved |
| [ ] | `course3:2:combined:6.3` | Electrical work, electrical power and battery capacity | Leaf | Unresolved |
| [ ] | `course3:2:combined:7.1` | Industrial tour | Leaf | Unresolved |
| [ ] | `course3:2:combined:8.1` | Functional English | Leaf | Unresolved |
| [ ] | `course3:2:combined:9.1` | Work Ethics | Leaf | Unresolved |
