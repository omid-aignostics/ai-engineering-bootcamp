# Competitor comparison

What already exists to help cancer patients find trials, and where our app fits in.
Researched 2026-11-22 with web searches; the tools were not tried out by hand.
Main plan: [PLAN.md](PLAN.md).

Words used below:
- **Registry:** an official online database that lists clinical trials.
- **Matching:** checking a patient's details against a trial's entry rules, to see which
  trials might fit.
- **CTIS:** the EU's official trial registry, run by the European Medicines Agency (EMA).
- **Tumour board:** a hospital meeting where cancer specialists discuss patients.

## Summary

| Type | Examples | Good at | Weak at |
|---|---|---|---|
| EU official registry | CTIS public portal (euclinicaltrials.eu), with a trial map since March 2025 | Lists all trials in the EU; free; map by area and illness; shows contacts at the hospitals | Written for researchers; lists trials but does not help decide which might fit; map was English-only at launch; no official way for other apps to read its data |
| National services | See "By country" below | Trusted, free, in the local language, often with a real person on the phone | Each covers one country; mostly simple keyword search; phone help limited by staff and opening hours |
| European companies | Klineo (France), Trialing (Spain), myTomorrows (Netherlands), Monsana, Ancora.ai (Switzerland) | Klineo sends alerts and did best in an independent hospital test; myTomorrows has human helpers | Mostly one country, or sold to hospitals; several work with drug companies; some need the full medical record |
| AI tools in hospitals | MatchMiner-AI (Dana-Farber), PRISM (Mount Sinai), Mednet TrialMatch, TrialGPT (NIH), TrialMatchAI (research, Netherlands/France) | Best matching quality, because they read the full medical record | Patients cannot use them; mostly in the USA; mostly tested on past cases, not live |
| US patient tools | ClinicalTrials.gov, the US cancer institute's search and phone line, BreastCancerTrials.org, Massive Bio, Leal Health, Antidote | Largest registry in the world; some free, disease-specific sites | Focused on the USA; company tools collect detailed health data and are often paid by drug companies |
| General AI chatbots | ChatGPT, Claude | Easy to use, plain language | Invent trials or miss them: in one study, GPT-4 without access to a registry found none of the right trials |

## By country (services for patients)

| Country | Service | Notes |
|---|---|---|
| Germany | Krebsinformationsdienst (free phone 0800 420 30 40, email), DRKS (BfArM), DKTK register | Human help by phone; registers in researcher language |
| Austria | National information point for cancer trials | Helps search the EU register |
| Netherlands | kanker.nl trial overview (IKNL) | Heyleys (iClusion's patient portal, 2021) appears inactive (unverified) |
| UK | Cancer Research UK database and nurses, NIHR Be Part of Research | Strong human support |
| Sweden | Cancerstudier i Sverige | About 291 open studies at 37 hospitals (Dec 2025); Swedish only |
| Norway | helsenorge.no clinical trials overview | New version launched 2026-05-20 |
| Denmark | Danish Cancer Society, cancerforsøg.dk | Site did not load on 2026-11-22 (unverified) |
| Finland | Hospital lists only (e.g. HUS) | No national patient finder found |
| Italy | AIFA site map (= the EMA/CTIS map) | AIOM map planned, date unknown |
| Spain | REec (national register), hospital search pages | Trialing's app is aimed at oncologists |

## What the evidence says

- **Matching tools make mistakes.** A 2024 study, presented at Europe's largest cancer
  conference (ESMO), tested public matching tools from France, Spain and the UK on real
  patients from a tumour board. Most of the top suggestions contained errors. About a
  quarter of the errors were trials that were no longer taking patients. Lesson for us:
  check that each trial is still open, show the date of the information, and let the
  doctor review.
- **Distance is a barrier.** In Spain only 23% of the 561 hospitals that treat cancer offer
  trials, and 2 of the 17 regions have more than half of them. So patients often need to
  travel. (This figure comes from people linked to Trialing, so it is not independent.)
- **The doctor decides most of the time.** Most patients join a trial because their doctor
  suggests it. A tool for patients should help that conversation, not replace it.

## Our position (the gap)

We found no tool that does all of these at once:

1. Patients and relatives can use it on their own, without a doctor or hospital.
2. It asks a few simple questions instead of showing a complex search form.
3. Every reason it gives shows the exact sentence from the trial's rules.
4. It stores almost nothing: no account, a random code, automatic deletion.
5. It is independent: no drug company pays for referrals.

Our honest claim is clarity, privacy and independence. We do not claim better matching
than the hospital AI tools, which can read the full medical record.
Our weakest claim is "searches all of Europe", because the EU registry already does that.

## Limits of this research

- Only quick web searches; Eastern Europe is not covered, and no tool was tried by hand.
- Many numbers come from the companies' own websites, or are from 2024 or older.
- We did not read the companies' privacy policies.

## Sources

- Trial participation barriers: https://pmc.ncbi.nlm.nih.gov/articles/PMC6410951
- Accrual obstacles: https://www.ncbi.nlm.nih.gov/pmc/articles/PMC4843106/
- Eligibility readability: https://pmc.ncbi.nlm.nih.gov/articles/PMC4765646
- ClinicalTrials.gov for patients: https://globalforum.diaglobal.org/issue/february-2024/clinical-trial-results-on-clinicaltrials-gov-limited-value-and-utility-to-patients-and-professionals/
- ESMO 2024 matching tool comparison: https://oncologypro.esmo.org/meeting-resources/esmo-congress-2024/a-prospective-comparative-evaluation-of-automatic-trial-match-tools-in-a-molecular-tumor-board
- Spain disparities: https://pmc.ncbi.nlm.nih.gov/articles/PMC12836745/
- Trialing ESMO 2023 abstract: https://oncologypro.esmo.org/meeting-resources/esmo-congress-2023/addressing-clinical-trial-disparities-in-spain-a-digital-solution
- Trialing app listing: https://apps.apple.com/dk/app/trialing/id1536820385
- EMA CTIS: https://www.ema.europa.eu/en/human-regulatory-overview/research-development/clinical-trials-human-medicines/clinical-trials-information-system
- EMA trial map: https://www.ema.europa.eu/de/news/new-clinical-trial-map-launched-eu
- Krebsinformationsdienst: https://www.Krebsinformationsdienst.de/service/iblatt/iblatt-klinischestudien.pdf
- DKTK register: https://dktk.dkfz.de/en/clinical-platform/trials-register
- Austrian information point: https://www.sozialministerium.gv.at/Themen/Gesundheit/Nicht-uebertragbare-Krankheiten/Krebs/Nationale-Auskunftsstelle-zu-klinischen-Krebsstudien.html
- IKNL: https://iknl.nl/en/clinical-trials-office
- Heyleys / iClusion launch (2021): https://ioplus.nl/archive/en/new-platform-puts-experimental-cancer-therapy-within-reach-of-patients/
- Cancer Research UK: https://www.cancerresearchuk.org/find-a-clinical-trial
- NIHR Be Part of Research: https://bepartofresearch.nihr.ac.uk/news-and-features/cancer
- Cancerstudier i Sverige: https://cancercentrum.se/utvecklingsarbeteutbildning/forskningochinnovation/cancerstudierisverige.748.html
- Helsenorge clinical trials: https://www.helsenorge.no/en/clinical-trials/
- Norway new overview (2026): https://www.regjeringen.no/no/aktuelt/ny-oversikt-over-kliniske-studier-ved-norske-sykehus/id3160330/
- Danish Cancer Society: https://www.cancer.dk/fakta-kraeft/behandling-for-kraeft/forsoegsbehandling/
- AIFA trial-site map: https://www.aifa.gov.it/en/mappa-dei-centri-di-sperimentazione-clinica
- AIOM map (press): https://en.ilsole24ore.com/art/cancer-arrives-map-treatment-centres-and-clinical-trials-to-apply-for-AIsJTvBB
- Quirónsalud trial search: https://www.quironsalud.com/es/investigacion/ensayos-clinicos/buscador-ensayos-clinicos-area-paciente
- Klineo: https://thenextweb.com/news/startup-bags-e2m-cancer-clinical-trials-more-accessible
- myTomorrows and CUN: https://www.clinicaltrialsarena.com/news/mytomorrows-cun-ai-patient-trial-matching/
- Monsana: https://tech.eu/2025/09/23/monsana-raises-eur500k-to-speed-up-patient-access-to-clinical-trials/
- Ancora.ai: https://startupticker.ch/en/companies/ancora-ai-ag
- MatchMiner-AI: https://ds.dfci.harvard.edu/knowledge-systems/matchminer-ai/
- Mount Sinai PRISM: https://www.mountsinai.org/about/newsroom/2026/mount-sinai-launches-ai-powered-clinical-trial-matching-platform-to-expand-access-to-cancer-research
- Mednet TrialMatch study (SWOG): https://www.swog.org/node/1236481
- TrialGPT: https://pmc.ncbi.nlm.nih.gov/articles/PMC11574183
- TrialMatchAI: https://www.nature.com/articles/s41467-026-70509-w
- RAG GPT-4 trial matching (JMIR): https://jmir.org/2024/1/e60695
- NCI trial search help: https://www.cancer.gov/research/participate/clinical-trials-search/help
- BreastCancerTrials.org: https://www.breastcancertrials.org/bct_nation/about/index.seam?cid=2003
- Massive Bio: https://massivebio.com/page-breast-cancer-clinical-trials
- Leal Health: https://cancerletter.com/drugs-and-targets/20230602_10f/
- Antidote (Merck funding): https://pharmaphorum.com/news/merck-clinical-trial-matching-antidote
