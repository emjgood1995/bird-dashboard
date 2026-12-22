How every figure on this dashboard is produced, and where each method comes from. Sources are cited as (Author year) and listed in full at the end.

### 1. Recording and identification

A Raspberry Pi running **BirdNET-Pi** records the garden continuously and passes the audio to **BirdNET** (Kahl et al. 2021), a deep neural network that names the species it hears in short segments of sound and gives each identification a score between 0 and 1. Detections above the recorder's own minimum score are saved to a database, together with a short audio clip.

**What the score means.** BirdNET's score looks like a probability but isn't one: it is a unitless value that usually rises with accuracy, by a different amount for each species (Wood & Kahl 2024). A score of 0.8 can be very reliable for one bird and unreliable for another. This is why the dashboard measures accuracy per species instead of trusting one fixed cut-off (section 3).

**How the data reach the dashboard.** Each night the Pi uploads a compressed copy of the database at 03:30, and a selection of clips at 03:45, to cloud storage (Cloudflare R2). The dashboard reads from there. Clips are thinned to stay within the free storage allowance: up to 5 per species per day are kept for 6 months, plus the 2 least confident per species per day for 30 days, the 3 best ever per species, and every clip of species with fewer than 200 detections. A separate random sample is kept indefinitely for calibration (section 3).

**Recorder uptime.** BirdNET-Pi logs detections, not when it was running, so outages are inferred. A day with no detections, or with under 20% of the median of the 15 days around it (ignoring silent days), is flagged on Data Quality → Checks. Analyses that compare days ("Unusual this week") use only days the recorder was running normally.

### 2. Which detections are shown

The sidebar's **Detections to show** setting has three options:

- **Verified (default).** Species that have been calibrated (section 3) use their own measured rule. All other species have their *one-off detections* hidden.
- **Hide one-off detections.** On any day a species was detected only once, that detection is hidden.
- **Everything.** No filtering.

**The one-off rule.** A bird close enough to be recorded almost always calls more than once. At this site, species that were certainly present had a lone detection on only 3.3% of their days, so a single detection on its own is weak evidence. The rule is counted over everything the recorder saved, so moving the confidence slider doesn't change which detections count as one-offs. It judges evidence only: no detection is hidden because of the time of day, the season or how rare a species is.

The **Minimum confidence** slider then removes anything scoring below the value chosen.

### 3. Calibration: measuring accuracy per species

This follows the approach of Singer et al. (2024), who showed that species-specific rules, using both the score and the pattern of nearby detections, reach high precision for far more species than one universal threshold.

**Sampling.** Each night the Pi takes a random sample of the previous day's detections, stratified by species and by six score bands of width 0.05 starting at 0.70. It takes at most 2 clips per species, per band, per day, until each band holds 25. Spreading the sample over the whole score range, and over many days, means the answers describe all of a species' detections rather than only the confident ones or one morning.

**Blind listening.** On Calibrate each clip is played next to a reference recording, with its score, date, time and that day's activity hidden, so they can't influence the answer. Each clip is answered *Yes*, *No* or *Can't tell*. *Can't tell* counts as not confirmed, as in Singer et al. (2024). A clip can also be put aside with *Come back to this*; that isn't an answer, and the clip doesn't count until it is answered.

**Reference recordings and similar species.** For each species, up to six reference recordings are drawn from Wikimedia Commons, one of each kind first (song, call, alarm, flight call), because birds have several quite different calls. A collapsed **Similar species to rule out** section offers comparisons, chosen per species and never per clip, so they carry no hint about any one clip:
- **Your own notes:** species you've said its clips really were. When answering *No*, you can optionally note what it was instead.
- **Close relatives:** species the recorder has also picked up at this site, in the same genus first and then the same family, with the commoner species here first. Families come from GBIF's backbone taxonomy (GBIF Secretariat 2023).

It stays collapsed so the main reference is heard first, which limits any nudge towards *No*. The *instead* notes build a site-specific record of what BirdNET mistakes for what (Accuracy → Mistaken for). They don't enter the accuracy calculations.

**Weighting.** The sample deliberately takes equal numbers from each band, but real detections are not spread evenly (most score highly). Each answer is therefore weighted by the number of detections in its band divided by the number answered in that band. This is inverse-probability weighting, so the results describe the full set of detections rather than the sample.

**Evidence for each detection.** Following Singer et al. (2024), each detection is described by its own score and, for windows of ±9 seconds, 1 minute, 10 minutes, 1 hour and 24 hours around it:
- how many other detections of the same species there were;
- how many of those scored at least 0.80, 0.90 and 0.95;
- their average score.

**Choosing a rule.** Singer et al. (2024) fitted conditional inference trees. This dashboard uses a simpler, fully transparent equivalent: it tries every rule of up to two conditions, each drawn from a grid of cut-offs on the evidence above (for example "score ≥ 0.85 and at least 2 other detections within 1 hour"), using the following criteria:
- **Accuracy:** a rule must be at least **{target_pct}** correct (weighted precision).
- **Support:** at least {min_support} answered clips must pass the rule, so it can't succeed on a lucky few.
- **Selection:** of the rules that qualify, the one that keeps the most of the species' detections is chosen.
- **Keep everything:** if the species is already at least {target_pct} correct with no filtering, every detection is kept.

**When a species is judged.** A species needs at least {min_answered} answers spread across at least {min_bands} score bands. Until then it is *pending* and the one-off rule applies. If no rule reaches the target, the species is *unreliable*: its detections are still shown, with a warning badge.

**Uncertainty.** Each proportion is reported with a 95% **Wilson score interval** (Wilson 1927), which behaves well for small samples and proportions near 0 or 1. For weighted results the interval uses **Kish's effective sample size**, (Σw)² / Σw² (Kish 1965), so unequal weights don't overstate certainty.

**An honest check.** A rule chosen and tested on the same answers will look better than it really is. **5-fold cross-validation** (Stone 1974) guards against this: the rule is chosen on four-fifths of the answers and tested on the remaining fifth, five times over. The resulting held-out precision is shown on Accuracy beside the in-sample figure.

**What isn't measured.** Calibration measures *precision*: of the detections kept, how many are right. It does not estimate birds that were present but never detected (false negatives), so absence from the dashboard is not evidence of absence.

### 4. Headlines and comparisons

**Typical range.** Headlines compare the period shown with every period of the same length on record. For example, a 7-day total is compared with every 7-day window. The shaded *typical* band is the middle half of those values (25th to 75th percentile), and the line inside it is the median. Using percentiles rather than an average keeps one exceptional day from distorting what counts as typical.

**Comings and goings.**
- A *new arrival* was heard in the latest 14 days but not in the 30 days before. It is labelled *Returning* if it was ever recorded earlier, otherwise *First ever*.
- A species has *gone quiet* if it was heard on 5 or more days in those 30 days but not at all in the latest 14.

**Unusual this week.** Each species' daily detections over the latest 7 days are compared with the 28 days before, using only days the recorder was running normally. The method is the same as the weather comparison (section 7), but without the month adjustment:
- **Effect:** the ratio of average daily activity in the two periods, divided by the same ratio for all birds together. Activity often rises or falls across the board, for example as autumn turns to winter, so this flags only species that broke from the general pattern. The same resampled days are used for each species and for the total, so the two ratios are directly comparable.
- **Uncertainty:** a bootstrap 95% range.
- **Clear differences:** must also pass a 10% false discovery rate.
- **Who's included:** a species must be heard on at least 5 of the 35 days, and be present in the earlier four weeks (brand-new arrivals appear under Comings and goings instead).
- **Why not compare with this time last year?** That needs at least a year of data. Until then, comparing with the previous four weeks is the fairest baseline available.

**Conservation headlines.**
- **Tags:** any headline naming a Red- or Amber-listed species is tagged, e.g. "(Red-listed)".
- **Red-listed species against usual:** the number of Red-listed species heard is compared with every same-length period on record. A headline appears when it is above the 75th or below the 25th percentile.
- **Probably gone for the year:** a summer visitor heard on 10+ days this year is reported once the time since it was last heard is both at least 10 days and longer than any gap since it arrived. This reads the bird's own pattern, not the calendar.
- **Diet mix:** the share of each AVONET diet group is compared with the same weeks one year earlier (needs a year of data). A change of 15 percentage points or more makes a headline.
- **Unusual this week:** the clearest results of the comparison above become headlines too.

### 5. Trends and the bird community

**Diversity** (Community → Make-up & diversity) is calculated from each species' share of the detections, p:
- **Shannon index**, H′ = −Σ p ln p (Shannon 1948). It is more sensitive to rare species.
- **Simpson index**, 1 − Σ p² (Simpson 1949). It is more sensitive to the commonest species.

Higher values mean detections are spread more evenly across more species.

**Caveat.** Detections count calls and songs, not individual birds, and loud or vocal species are over-represented. Read these indices as a measure of *what was heard*, not of the birds present.

**Year list and species still to find.** Alongside the running total, the number of species detectable at this site is estimated with the bias-corrected **Chao2** estimator (Chao 1987). Each day of recording counts as one sample. The estimator uses how many species were heard on only one day (Q1) and on exactly two days (Q2): the extra species expected are ((m − 1) / m) × Q1(Q1 − 1) / (2(Q2 + 1)), where m is the number of days. Many species heard only once or twice means more are probably still undetected (Colwell & Coddington 1994).

The 95% range uses Chao's variance formula with a log-normal interval, so it can never fall below the number already recorded. Because the estimate leans on rarely heard species, misidentifications inflate it. It is calculated on whatever the **Detections to show** setting allows, and *Verified* gives the fairest figure.

**Migration timeline** (Community → Seasonal calendar). For summer visitors, winter visitors and passage migrants (by UK status), each species' first and last day heard is shown, with a tick for every day in between on which it was recorded:
- Winter visitors' seasons run July to June, so a winter isn't split at New Year.
- A species heard within two days of the start or end of the period shown is marked as already present (◀) or still present (▶), because its true arrival or departure lies outside the record.

**Habitat groups.** *Community → Make-up & diversity*, grouped by *Habitat*, groups species by their UK breeding habitat from BoCC5 (farmland, woodland, lowland wetland, coastal, upland, urban). These are the groupings behind the UK government's farmland, woodland and wetland bird indicators. *No single habitat* covers widespread generalists and birds that only visit outside the breeding season.

**Conservation tab** (Community → Conservation).
- **Share of concern:** each week, the share of species heard that are Red or Amber listed.
- **Red-list watch:** every day each Red- (or Amber-) listed species was heard this year.
- **Aerial insect-eaters:** species with AVONET's *aerial* lifestyle and *invertivore* diet (Swift, swallows and martins). It shows when they were present, and their response to warmth, wind and rain using the weather method in section 7.

### 6. Daily rhythms

**Times.** All times are UK clock time (GMT or BST). Sunrise and sunset come from Open-Meteo (section 7) and are converted to the same clock.

**Dawn chorus.** For each morning a species was heard, its first detection is measured in minutes before or after that day's sunrise. The chart shows the median and the middle half (25th to 75th percentile) across mornings, so one early or late morning doesn't move a species' position much.

**Night-time birds.** Species detected in full darkness, from one hour after sunset until two hours before sunrise. If sunrise times are unavailable, 23:00–03:00 is used. Owls call at night and Robins often sing under streetlights, but for most garden birds a lot of night-time detections suggests BirdNET is mistaking another sound, so those species are worth calibrating. Nothing is hidden because of the hour.

### 7. Weather

Shown on Trends → Weather.

Daily maximum and minimum temperature, total rainfall and maximum wind speed come from the **Open-Meteo** historical weather API (Zippenfenig 2023), which is based on the **ERA5** reanalysis (Hersbach et al. 2020).

**How the comparisons work.**
- Each comparison uses whole days: one day's weather against that day's birds.
- A day counts as rainy from a chosen rainfall (1 mm by default).
- Wind is grouped into 0–10, 10–20, 20–30 and 30+ km/h.
- Trend lines are ordinary least-squares straight lines.

These describe association, not cause: for example, a cold day can also be a short winter day.

**Which species respond to the weather.** This compares each species' activity across kinds of weather while keeping the time of year out of it:
- **Like with like.** Each day is compared only with days in the same month. A species' activity on a day is its detections divided by its average for that month, using only months in which it was heard on at least 3 days. Without this step, "warm days" would mostly mean "summer", and summer visitors would wrongly look like birds that prefer warmth.
- **The groups.** For wind and warmth, the windiest (or warmest) third of each month's days is compared with the calmest (or coolest) third. For rain, rainy days are compared with dry days, at the threshold chosen on the page.
- **The effect** is the average activity in the first group divided by the average in the second, shown as a percentage change. A species needs to have been heard on at least 20 days, with at least 8 days in each group.
- **Uncertainty.** 95% ranges come from a bootstrap: days are resampled 1,000 times (Efron & Tibshirani 1993).
- **Testing many species at once.** At a 95% level, roughly 1 in 20 species would show a "difference" by chance alone. A difference is therefore called *clear* only if it also passes a 10% false discovery rate (Benjamini & Hochberg 1995). Differences whose range excludes no change but which fail that test are shown as *possible*.
- **Hearing versus behaviour.** Wind and rain add noise and make every bird harder to detect. The *All birds* line shows that overall shift, so a species is only behaving differently if it sits clearly away from that line, not just away from zero.

### 8. How species relate

The **NMDS** map places species with similar timing near each other.

**Timing profiles.** Each species' detections are counted by month (or by season) and turned into proportions, so a common and a scarce species with the same timing look alike.

**Building the map.**
- Differences between species are measured with **Bray–Curtis dissimilarity** (Bray & Curtis 1957).
- **Non-metric multidimensional scaling** (Kruskal 1964) finds the two-dimensional layout that best keeps the *rank order* of those differences. It runs from 10 random starting points and keeps the best.

**How well the map fits.** The *stress* value measures this. Following Clarke (1993):
- below 0.05 is excellent;
- below 0.1 is good;
- below 0.2 is usable;
- higher values make the layout only a rough guide.

### 9. Species information, recordings and spectrograms

**Descriptions** come from Wikipedia's page summaries.

**Reference recordings** come from **xeno-canto** (xeno-canto.org), the community archive of wildlife sound recordings. The app asks for recordings of the species rated A or B for quality and under two minutes long, from the UK first, topped up from elsewhere in Europe when the UK has too few. Recordings with no other species named in the background come first. You first choose the type of sound (song, call, alarm, flight call), using the type the recordist gave, so a short call can be compared against a call rather than a song. A list then offers up to ten recordings of that type, best first, each showing where it was made, its quality grade, length and recordist. Each recording is credited with its XC number, country, recordist and Creative Commons licence, linking to its xeno-canto page. If xeno-canto can't be reached, recordings come from Wikimedia Commons instead, labelled from each file's description.

**Spectrograms** are drawn from the audio itself with a short-time Fourier transform (SciPy: Virtanen et al. 2020):
- 1,024-sample segments with 75% overlap;
- power shown in decibels;
- display limited to 0–12 kHz and the first 12 seconds;
- background noise faded out below the 60th percentile, never more than 60 dB below the loudest point.

Garden and reference spectrograms always share the same time and frequency scales, so they can be compared directly.

**Seasonality** on each profile shows two strips of twelve months:
- **Across the UK:** records of the species from GBIF (GBIF.org occurrence data), restricted to Great Britain and Northern Ireland (country code GB), human observations, 2005–2025. Each month's count is divided by the count of *all* UK bird records that month, then scaled so the species' peak month is darkest. Dividing by all bird records corrects for recorder effort: far more people go birding in spring than in November, which would otherwise make every species look commoner in spring. Species with fewer than 100 UK records are not shown, because the pattern would be noise.
- **In your garden:** this site's detections in each month divided by the number of days recorded that month, again scaled to the peak month. Months with no recordings are hatched rather than shown as empty.

The months shown are taken from the data, never set by hand.

**Distribution** is GBIF's map of UK record density, in hexagons, over all years. It shows where people have recorded the species, so well-watched areas look denser than remote ones; it is not a population estimate. Only the species' GBIF identifier is sent, never this site's location. The base map is GBIF's own (OpenMapTiles, from OpenStreetMap).

**UK population trend** on each profile is the change in the species' UK breeding population published with the **BTO/JNCC/RSPB Breeding Bird Survey** dataset (Massimino et al. 2025; release "2025 (1994–2024 data)"). Volunteers count birds along two 1 km transects in a stratified random sample of about 3,500 1 km squares, twice each spring. The BTO models the counts as an index, smooths it, and publishes the percentage change over 28, 10 and 5 years with bootstrapped 95% confidence limits. The profile shows those figures unchanged; changes the BTO marks as not significant (p ≥ 0.05) are shown as *Unclear* (and described as "no clear change"), with the estimate in the tooltip. They describe the UK breeding population, so they say nothing about this garden or about winter visitors. Species the survey records too rarely have no trend, and species with rare or sensitive breeding sites (e.g. Redwing, Hawfinch) are withheld from the dataset. Names are matched as for the other reference lists, so BirdNET's *Corvus monedula* finds the survey's *Coloeus monedula*.

The chart beside the figures is a yearly index (1995 = 100) rebuilt here from the survey's published counts, following the method in the dataset's metadata, because the BTO publishes the changes but not the yearly index. For each square (an adjacent square joined to its parent, counting as twice the effort) and year, the count is the larger of the early and late visits, summed over distance bands and transect sections. Squares surveyed in only one year, and squares where the species was never recorded, are dropped; surveyed years without the species count as zero. A Poisson model of count against square and year, weighted by how many 1 km squares each surveyed square represents in its region, gives each year's index (the dots), which is smoothed with a spline of 0.3 × the number of years in degrees of freedom (the line). The rebuilt changes match the published ones closely (median difference about 2 percentage points; 318 of 326 inside the published 95% range). The chart is left out where they disagree (Golden Plover and Red-legged Partridge), and for sensitive species whose counts aren't in the dataset (e.g. Red Kite, Barn Owl). It isn't the BTO's own analysis, which is why the figures shown are the BTO's published ones. `scripts/build_bbs_trends.py` rebuilds `species_bbs_trends.json` from the published files. The BTO/JNCC/RSPB Breeding Bird Survey is a partnership jointly funded by the BTO, RSPB and JNCC, with fieldwork conducted by volunteers.

**Survey map.** The profile map can switch from GBIF records to *Survey counts by year (BBS)*: the Breeding Bird Survey's counts mapped in hexagons, with a slider and play button through three-year windows from 1994–96 to 2022–24. Each surveyed site (a randomly chosen 1 km square, joined to any adjacent square) counts as one or two squares' worth of effort, and its count for a year is the larger of the two spring visits, as for the trends. A hexagon's value is all the birds counted in its sites over the three years divided by the number of square-years surveyed: *birds per surveyed square*. Hexagons with squares surveyed but none counted are grey; hexagons with no squares surveyed are left blank, because not surveyed isn't the same as absent. Colours are five classes at the 20th, 40th, 60th and 80th percentiles of the species' non-zero values across all windows, so the same colour means the same count in every window. The hexagons use GBIF's density-map grid exactly (flat-topped, 38 columns per Web Mercator tile, one worldwide lattice per zoom level; checked against 1,723 of GBIF's own hexagons), so they line up with the GBIF map: about 20 km across at the starting zoom and 40 km zoomed out. Finer hexagons aren't offered, because most would hold a single square. Even at 20 km a hexagon holds a median of about three squares a year, so single hexagons are noisy; the map is for broad patterns. Sensitive species aren't in the counts, so they have no survey map. `scripts/build_bbs_maps.py` builds the per-species files in `bbs_maps/`.

**Diet** is each species' trophic niche from **AVONET** (Tobias et al. 2022), using its own categories:
- *Invertivore*, *Granivore*, *Frugivore*, *Nectarivore* and *Herbivore*: at least 60% of food from that source. AVONET's land and water herbivores are combined here.
- *Aquatic predator*: animals taken from water, whether fish or invertebrates.
- *Vertivore*: land vertebrates.
- *Scavenger*.
- *Omnivore*: no single source reaches 60%.

AVONET was adopted wholesale, rather than mixed with judgements, so the categories are consistent and citable. Names are matched on the eBird taxonomy, as BirdNET uses. A species heard for the first time takes its AVONET diet automatically.

**UK status** (Resident, Summer visitor, Winter visitor, Passage migrant, Scarce visitor, Rare vagrant, Introduced) comes from this project's lookup table, checked against official lists:
- the **BOU British List** (British Ornithologists' Union, 2026), for whether a species is on the List and whether it is introduced (Category C);
- the BOU list's marking of **British Birds Rarities Committee** species, for *Rare vagrant*.

No published dataset gives UK seasonal status directly. Residency was reviewed by hand, prompted by AVONET's migration field, which describes each species' whole world range. The table covers every species on the British List. A species BirdNET names that isn't in it is shown as *Review Recording*; this is almost always a misidentification of a bird that doesn't occur in Britain.

The dashboard can't edit these labels. Diet, status and conservation status come only from the sources above, so every label can be traced to a published list.

**Conservation status** is the species' listing in **Birds of Conservation Concern 5** (Stanbury et al. 2021), the UK's joint review by the BTO, RSPB, JNCC and others. Each species that breeds or winters here is scored on its historical decline, recent population and range trends, population size, localisation, international importance, and global and European threat status:
- **Red:** highest concern. Mostly species whose UK numbers or range have roughly halved in recent decades; also severe historical declines that haven't recovered, and globally threatened species.
- **Amber:** moderate concern, for example a moderate decline, recovery from an earlier decline, a rare or very localised UK population, a large share of the European population living here, or concern at European level.
- **Green:** assessed and not meeting any Red or Amber criterion.
- **Former breeder:** used to breed regularly in the UK but no longer does (for example Golden Oriole), so not placed on a list.
- **Not assessed:** not part of the review, mainly rare vagrants and introduced species.

The exact numerical thresholds for each criterion are set out in Stanbury et al. (2021).

**How the checks are done.** `scripts/validate_species_tables.py` re-runs the comparison and writes `reference_data/species_validation.csv`; `scripts/fetch_reference_data.py` re-downloads the source files. Species without a status are listed as *Review Recording* until one is set. Status and conservation are used for grouping and colour; they only hide species if you choose a status filter in the sidebar.

### 10. Limitations

- **One site.** All accuracy figures and typical ranges are specific to this garden and this microphone. They shouldn't be applied elsewhere.
- **Detections, not birds.** One bird singing all morning produces many detections. Counts measure vocal activity, not numbers of individuals.
- **No detection probability.** Quiet, distant or infrequently calling species are under-recorded, and calibration does not correct for this.
- **Calibration is only as good as the answers.** Similar-sounding species can be hard to tell apart by ear, and *Can't tell* is counted as wrong. As a result, accuracy is if anything under-stated.

### References

- Benjamini, Y. & Hochberg, Y. (1995). Controlling the false discovery rate: a practical and powerful approach to multiple testing. *Journal of the Royal Statistical Society: Series B* 57(1), 289–300. [doi:10.1111/j.2517-6161.1995.tb02031.x](https://doi.org/10.1111/j.2517-6161.1995.tb02031.x)
- British Ornithologists' Union (2026). *The British List: a checklist of birds of Britain*, 10th edition with 58th BOURC report updates (AviList taxonomy, 3 February 2026). [bou.org.uk/british-list](https://bou.org.uk/british-list/)
- Bray, J. R. & Curtis, J. T. (1957). An ordination of the upland forest communities of southern Wisconsin. *Ecological Monographs* 27(4), 325–349. [doi:10.2307/1942268](https://doi.org/10.2307/1942268)
- Chao, A. (1987). Estimating the population size for capture-recapture data with unequal catchability. *Biometrics* 43(4), 783–791. [doi:10.2307/2531532](https://doi.org/10.2307/2531532)
- Clarke, K. R. (1993). Non-parametric multivariate analyses of changes in community structure. *Australian Journal of Ecology* 18(1), 117–143. [doi:10.1111/j.1442-9993.1993.tb00438.x](https://doi.org/10.1111/j.1442-9993.1993.tb00438.x)
- Colwell, R. K. & Coddington, J. A. (1994). Estimating terrestrial biodiversity through extrapolation. *Philosophical Transactions of the Royal Society of London B* 345(1311), 101–118. [doi:10.1098/rstb.1994.0091](https://doi.org/10.1098/rstb.1994.0091)
- Efron, B. & Tibshirani, R. J. (1993). *An Introduction to the Bootstrap*. New York: Chapman & Hall.
- xeno-canto Foundation (2026). xeno-canto: sharing wildlife sounds from around the world. API v3, accessed live and cached for one day. [xeno-canto.org](https://xeno-canto.org/)
- GBIF.org (2026). GBIF occurrence search and maps API: UK bird records, accessed live and cached for 30 days. [gbif.org](https://www.gbif.org/)
- GBIF Secretariat (2023). GBIF Backbone Taxonomy. Checklist dataset. [doi:10.15468/39omei](https://doi.org/10.15468/39omei)
- Hersbach, H. et al. (2020). The ERA5 global reanalysis. *Quarterly Journal of the Royal Meteorological Society* 146(730), 1999–2049. [doi:10.1002/qj.3803](https://doi.org/10.1002/qj.3803)
- Kahl, S., Wood, C. M., Eibl, M. & Klinck, H. (2021). BirdNET: a deep learning solution for avian diversity monitoring. *Ecological Informatics* 61, 101236. [doi:10.1016/j.ecoinf.2021.101236](https://doi.org/10.1016/j.ecoinf.2021.101236)
- Kish, L. (1965). *Survey Sampling*. New York: Wiley.
- Kruskal, J. B. (1964). Multidimensional scaling by optimizing goodness of fit to a nonmetric hypothesis. *Psychometrika* 29(1), 1–27. [doi:10.1007/BF02289565](https://doi.org/10.1007/BF02289565)
- Massimino, D. et al. (2025). The Breeding Bird Survey of the United Kingdom. *Global Ecology and Biogeography* 34, e13943. [doi:10.1111/geb.13943](https://doi.org/10.1111/geb.13943). Data (CC BY-NC 4.0): [doi:10.5281/zenodo.18598453](https://doi.org/10.5281/zenodo.18598453)
- Pedregosa, F. et al. (2011). Scikit-learn: machine learning in Python. *Journal of Machine Learning Research* 12, 2825–2830. (Used for NMDS.)
- Shannon, C. E. (1948). A mathematical theory of communication. *Bell System Technical Journal* 27(3), 379–423. [doi:10.1002/j.1538-7305.1948.tb01338.x](https://doi.org/10.1002/j.1538-7305.1948.tb01338.x)
- Simpson, E. H. (1949). Measurement of diversity. *Nature* 163, 688. [doi:10.1038/163688a0](https://doi.org/10.1038/163688a0)
- Singer, D., Hagge, J., Kamp, J., Hondong, H. & Schuldt, A. (2024). Aggregated time-series features boost species-specific differentiation of true and false positives in passive acoustic monitoring of bird assemblages. *Remote Sensing in Ecology and Conservation* 10(4), 517–530. [doi:10.1002/rse2.385](https://doi.org/10.1002/rse2.385)
- Stone, M. (1974). Cross-validatory choice and assessment of statistical predictions. *Journal of the Royal Statistical Society: Series B* 36(2), 111–133. [doi:10.1111/j.2517-6161.1974.tb00994.x](https://doi.org/10.1111/j.2517-6161.1974.tb00994.x)
- Stanbury, A. et al. (2021). The status of our bird populations: the fifth Birds of Conservation Concern in the United Kingdom, Channel Islands and Isle of Man and second IUCN Red List assessment of extinction risk for Great Britain. *British Birds* 114, 723–747. Data: [doi:10.5061/dryad.cc2fqz672](https://doi.org/10.5061/dryad.cc2fqz672)
- Tobias, J. A. et al. (2022). AVONET: morphological, ecological and geographical data for all birds. *Ecology Letters* 25(3), 581–597. [doi:10.1111/ele.13898](https://doi.org/10.1111/ele.13898)
- Virtanen, P. et al. (2020). SciPy 1.0: fundamental algorithms for scientific computing in Python. *Nature Methods* 17, 261–272. [doi:10.1038/s41592-019-0686-2](https://doi.org/10.1038/s41592-019-0686-2)
- Wilson, E. B. (1927). Probable inference, the law of succession, and statistical inference. *Journal of the American Statistical Association* 22(158), 209–212. [doi:10.1080/01621459.1927.10502953](https://doi.org/10.1080/01621459.1927.10502953)
- Wood, C. M. & Kahl, S. (2024). Guidelines for appropriate use of BirdNET scores and other detector outputs. *Journal of Ornithology* 165(3), 777–782. [doi:10.1007/s10336-024-02144-5](https://doi.org/10.1007/s10336-024-02144-5)
- Zippenfenig, P. (2023). Open-Meteo.com Weather API [computer software]. Zenodo. [doi:10.5281/zenodo.7970649](https://doi.org/10.5281/zenodo.7970649)

**Software.** BirdNET-Pi (open-source recorder software built on BirdNET), Streamlit, pandas, NumPy, SciPy, scikit-learn and Plotly.
