"""Every text on the family page (app_page.py), in English and German.

Writing rules for both languages (PLAN.md): short sentences, everyday words, never "eligible" /
"geeignet", "qualify" or a score. English: "the patient", never "you" for the patient.
German (decided 2026-12-11): natural German as on a good patient-information site, polite "Sie",
and no labels for the person ("Betroffene", "erkrankte Person" sound negative or stiff): phrase
questions without naming anyone ("Alter", "Wie weit ist eine regelmäßige Anfahrt möglich?") and
say "Behandlungsteam" for the doctors.
Keys use {placeholders} filled with str.format.
"""

LANGUAGES = {"en": "English", "de": "Deutsch"}

TEXTS = {
    "en": {
        "page_title": "Clinical Trial Search",
        "name": "Clinical Trial Search",
        "subtitle": "Open cancer trials nearby",
        "trust": ":material/verified: Data from [ClinicalTrials.gov](https://clinicaltrials.gov), the public trial "
                 "registry of the US National Institutes of Health &nbsp;&nbsp; :material/lock: No name, no account "
                 "&nbsp;&nbsp; :material/volunteer_activism: Independent and free",
        "intro": "Clinical trials can open up new treatment options. Answer four short questions to see which "
                 "trials nearby are looking for participants.",
        "have_code": "Saved search",
        "code_label": "Your four-word code",
        "continue": "Open",
        "age": "Age group",
        "sex": "Sex",
        "sex_help": "Men can also get breast cancer.",
        "female": "Female",
        "male": "Male",
        "city": "Nearest larger city",
        "city_help": "Germany only for now.",
        "travel": "Regular travel",
        "travel_help": "Many trials need regular visits, often every few weeks, for months. Pick a distance that is "
                       "manageable that often.",
        "choose": "Choose",
        "choose_city": "Choose a city",
        "choose_distance": "Choose a distance",
        "answer_first": "Answer the four questions above. Open trials nearby then appear right here.",
        "searching": "Looking for open trials...",
        "none_found": "No open trials {reach} yet.",
        "none_found_tip": "A wider travel distance may help. The care team may also know other options.",
        "found": "{total} open trials {reach}",
        "kind_all": "All",
        "kind_treatment": "Treatment",
        "kind_observational": "Observational",
        "kind_help": "Treatment studies test a new treatment. Observational studies only collect information; the "
                     "treatment stays the same.",
        "list_note": "Sorted by distance. The short descriptions are written by AI from each trial's official text. "
                     "Only the study team can say whether taking part is possible. Ask them too how often visits are "
                     "needed and whether travel costs are paid.",
        "treatment_study": "A new treatment is being tested here.",
        "observational_study": "The treatment stays as it is; the trial only collects information.",
        "in_city": "In the city",
        "km_away": "About {km} km away",
        "unnamed_site": "A study site (the registry does not name the hospital)",
        "official_page": "Official page",
        "map": "Map",
        "map_area": "Map of area",
        "map_help": "Opens Google Maps. Only the hospital's address is sent.",
        "map_area_help": "The hospital is not named, so the map shows its postcode area.",
        "details": "Details",
        "official_title": "Official title: {title}",
        "details_line": "Trial number {nct} · Looking for participants · Updated {date}",
        "by_ai": " · Short description written by AI from the trial text",
        "show_more": "Show more ({n} more)",
        "only_nearest": "Only the nearest {shown} of {total} trials are listed.",
        "hidden": "{n} trial(s) hidden: the AI read their rules as not for breast cancer.",
        "not_read": "{n} trial(s) are not summarised yet.",
        "doctor": ":material/stethoscope: **Talk the list over with the care team.** Doctors know the personal "
                  "situation and can help decide which trials to ask about. This page gives no medical advice.",
        "saved_same": "These answers are saved under a code.",
        "saved_changed": "The saved search still has the answers from when it was saved. Changes here are not saved.",
        "delete": "Delete my saved search",
        "deleted": "Deleted. Nothing is saved any more.",
        "code_shown": "The search is saved. This is the code. Write the four words down or take a screenshot.",
        "code_once": "We cannot show this code again. There is no way to recover a lost code.",
        "code_done": "Done, I have written it down",
        "save_title": "Save these answers for later",
        "save_text": "Only the four answers above would be saved, nothing else: no name, no medical details. The saved"
                     " search is deleted after 30 days without use.",
        "save": "Save",
        "reach_50": "within about 50 km of {city}",
        "reach_150": "within about 150 km of {city}",
        "reach_country": "anywhere in Germany",
        "reach_abroad": "within about 1,000 km of {city}, also abroad",
        "travel_up_to_50_km": "Up to about 1 hour (about 50 km)",
        "travel_up_to_150_km": "Up to about 2 hours (about 150 km)",
        "travel_whole_country": "Anywhere in the country",
        "travel_other_countries_too": "Also other countries",
        "travel_not_sure": "I'm not sure",
        "server_down": "The trial server did not answer. Please try again in a minute.",
        "error": "Something went wrong (error {code}). Please try again.",
        "col_summary": "What the trial is about",
        "col_type": "Treatment",
        "col_distance": "Distance",
        "col_place": "Place",
        "col_updated": "Updated",
        "treatment_short": "New treatment",
        "observational_short": "Treatment unchanged",
        "distance_help": "Straight-line distance from the chosen city to the nearest hospital taking part.",
        "click_row": "Click a row for details, the official page and a map.",
        "ask_team": "Ask the study team how often visits are needed and whether travel costs are paid.",
        "fetched": "Registry data checked {when}",
        "col_ctype": "Cancer type",
        "col_stage": "Stage",
        "col_prior": "Earlier treatment",
        "type_all": "All types",
        "type_only": "Only {types}",
        "type_or": " / ",
        "t_hr": "HR+",
        "t_her2": "HER2+",
        "t_tnbc": "Triple-negative",
        "stage_any": "All stages",
        "stage_early": "Only early",
        "stage_advanced": "Only advanced",
        "prior_any": "With or without",
        "prior_untreated": "Only without",
        "prior_treated": "Only after treatment",
        "medical_label": "From the medical report (optional, not stored)",
        "f_any": "All / don't know",
        "opt_early": "Early (not spread)",
        "opt_advanced": "Advanced (spread)",
        "opt_untreated": "Not treated yet",
        "opt_treated": "Already treated",
        "type_help": "The type is in the report on the tissue sample (pathology report).",
        "stage_help": "Advanced means: the cancer has spread to other parts of the body.",
        "prior_help": "Meant is earlier treatment of this cancer, e.g. surgery, radiotherapy or medicines.",
        "facets_note": "Cancer type, stage and earlier treatment were read by AI from each trial's rules. Whether "
                       "taking part is possible is checked by the study team.",
        "chip_city": "City",
        "reset_all": "Reset all filters",
        "who": "For people with cancer and their families.",
        "narrow": "Narrow the search",
        "cancer_type": "Cancer type",
        "cancer_breast": "Breast cancer",
        "cancer_help": "Breast cancer only for now. More cancer types will follow.",
        "what_is": "What is a clinical trial?",
        "what_is_text": "A carefully planned and closely supervised way of testing new treatments. Almost all of "
                        "today's cancer treatments were developed this way.",
        "what_is_points": "- **Checked and approved:** an independent ethics committee reviews every trial in "
                          "advance; trials of medicines are also approved by a federal authority.\n"
                          "- **Insured:** in trials of medicines, everyone taking part is covered by trial insurance.\n"
                          "- **Well cared for:** in cancer treatment trials, participants usually receive at least the "
                          "usual standard treatment.\n"
                          "- **Your decision:** detailed information beforehand, a free choice, and you can leave at "
                          "any time without disadvantages.",
        "next_step": "Next step: talk it over with the care team",
        "col_number": "No.",
        "study_n": "Trial {n}",
        "registry_nr": "Registry number {nct}",
        "lead": "**For people with breast cancer and their families.**",
        "gain_title": "What taking part in a trial can offer:",
        "gains": "- **New treatments**, often before they are widely available\n"
                 "- **More frequent check-ups**: changes are noticed earlier\n"
                 "- **Experienced specialist centres**\n"
                 "- **Always voluntary**: leaving is possible at any time, without disadvantages",
        "sorted": "Sorted by distance",
        "all_ages": "All age groups",
        "all_cities": "All of Germany",
        "city_first": "Choose a city first",
        "in_germany": "in Germany",
        "newest_first": "Newest entries first",
        "save_needs_all": "To save the search, choose all four criteria.",
        "photo_credit": "Photo: Vitaly Gariev / Unsplash",
        "step1": "Search criteria",
        "open_saved": "Have a code? Open a saved search",
        "step2": "Open trials nearby",
        "step2_wait": "The trials appear here as soon as all four questions are answered.",
        "step3": "Talk it over with the care team",
        "step3_text": "Doctors know the personal situation and can help decide which trials to ask about. This page "
                      "gives no medical advice.",
        "how_who_title": "Who it is for",
        "how_who": "For people with breast cancer and their families.",
        "how_gain_title": "What a trial can offer",
        "how_gain": "Access to new treatments and especially close medical care.",
        "how_steps_title": "How it works",
        "how_steps": "Answer four questions, see open trials nearby, talk them over with the care team.",
        "how_note": "This page gives no medical advice. Whether taking part is an option is for the care team to "
                    "discuss with you.",
        "questions_title": "Four short questions",
        "found_count": "{total} open trials",
        "found_where": "{reach} · sorted by distance",
        "table_note": "Click a row for details, the official page and a map. The short descriptions are written by AI "
                      "from each trial's official text.",
        "doctor_plain": "**Talk the list over with the care team.** Doctors know the personal situation and can help "
                        "decide which trials to ask about. This page gives no medical advice.",
        "trust_plain": "Data from [ClinicalTrials.gov](https://clinicaltrials.gov), the public trial registry of the US "
                       "National Institutes of Health · No name, no account · Independent and free",
    },
    "de": {
        "page_title": "Klinische Studien Suchmaschine",
        "name": "Klinische Studien Suchmaschine",
        "subtitle": "Offene Krebsstudien in Ihrer Nähe",
        "trust": ":material/verified: Daten aus [ClinicalTrials.gov](https://clinicaltrials.gov), dem öffentlichen "
                 "Studienregister der US-amerikanischen National Institutes of Health &nbsp;&nbsp; "
                 ":material/lock: Ohne Namen, ohne Konto &nbsp;&nbsp; :material/volunteer_activism: Unabhängig und kostenlos",
        "intro": "Klinische Studien können neue Behandlungsmöglichkeiten eröffnen. Beantworten Sie vier kurze "
                 "Fragen und sehen Sie, welche Studien in Ihrer Nähe gerade Teilnehmende suchen.",
        "have_code": "Gespeicherte Suche",
        "code_label": "Ihr Code aus vier Wörtern",
        "continue": "Öffnen",
        "age": "Altersgruppe",
        "sex": "Geschlecht",
        "sex_help": "Auch Männer können an Brustkrebs erkranken.",
        "female": "Frau",
        "male": "Mann",
        "city": "Nächste größere Stadt",
        "city_help": "Zurzeit nur Städte in Deutschland.",
        "travel": "Regelmäßige Anfahrt",
        "travel_help": "Viele Studien sind mit regelmäßigen Terminen verbunden, oft alle paar Wochen über mehrere "
                       "Monate. Wählen Sie eine Entfernung, die sich so oft gut schaffen lässt.",
        "choose": "Bitte wählen",
        "choose_city": "Stadt wählen",
        "choose_distance": "Entfernung wählen",
        "answer_first": "Beantworten Sie die vier Fragen oben. Die Studien in Ihrer Nähe erscheinen dann direkt hier.",
        "searching": "Studien werden gesucht …",
        "none_found": "Zurzeit keine offenen Studien {reach}.",
        "none_found_tip": "Mit einer größeren Entfernung finden sich vielleicht weitere Studien. Auch das "
                          "Behandlungsteam kennt möglicherweise andere Möglichkeiten.",
        "found": "{total} offene Studien {reach}",
        "kind_all": "Alle",
        "kind_treatment": "Behandlungsstudien",
        "kind_observational": "Beobachtungsstudien",
        "kind_help": "Behandlungsstudien testen eine neue Therapie. Beobachtungsstudien sammeln nur Daten – "
                     "die Behandlung bleibt, wie sie ist.",
        "list_note": "Sortiert nach Entfernung. Die Kurzbeschreibungen hat eine KI aus dem offiziellen Studientext "
                     "erstellt. Ob eine Teilnahme möglich ist, klärt das Studienteam. Fragen Sie dort auch, wie oft "
                     "Termine anstehen und ob Fahrtkosten übernommen werden.",
        "treatment_study": "Hier wird eine neue Behandlung getestet.",
        "observational_study": "Die Behandlung bleibt, wie sie ist; die Studie sammelt nur Informationen.",
        "in_city": "Im Stadtgebiet",
        "km_away": "Ca. {km} km entfernt",
        "unnamed_site": "Studienzentrum (Name im Register nicht angegeben)",
        "official_page": "Im Register ansehen",
        "map": "Karte",
        "map_area": "Karte (Umgebung)",
        "map_help": "Öffnet Google Maps. Übermittelt wird nur die Adresse der Klinik.",
        "map_area_help": "Die Klinik ist im Register nicht genannt. Die Karte zeigt deshalb das Postleitzahlgebiet.",
        "details": "Details",
        "official_title": "Offizieller Titel (Englisch): {title}",
        "details_line": "Studiennummer {nct} · Sucht Teilnehmende · Stand: {date}",
        "by_ai": " · Kurzbeschreibung von einer KI erstellt",
        "show_more": "Weitere {n} anzeigen",
        "only_nearest": "Angezeigt werden die {shown} nächstgelegenen von {total} Studien.",
        "hidden": "{n} Studie(n) ausgeblendet, weil sie laut KI nicht zu Brustkrebs gehören.",
        "not_read": "Für {n} Studie(n) gibt es noch keine Kurzbeschreibung.",
        "doctor": ":material/stethoscope: **Besprechen Sie die Liste mit dem Behandlungsteam.** Ärztinnen und Ärzte "
                  "kennen die persönliche Situation und helfen bei der Entscheidung, nach welchen Studien Sie "
                  "fragen möchten. Diese Seite ersetzt keine ärztliche Beratung.",
        "saved_same": "Diese Suche ist unter Ihrem Code gespeichert.",
        "saved_changed": "Gespeichert ist die Suche mit den ursprünglichen Antworten. Ihre Änderungen hier werden "
                         "nicht gespeichert.",
        "delete": "Gespeicherte Suche löschen",
        "deleted": "Gelöscht. Es ist nichts mehr gespeichert.",
        "code_shown": "Ihre Suche ist gespeichert. Das ist Ihr Code – bitte notieren Sie die vier Wörter oder "
                      "machen Sie ein Bildschirmfoto.",
        "code_once": "Der Code wird nur dieses eine Mal angezeigt. Geht er verloren, lässt sich die Suche nicht "
                     "wiederherstellen.",
        "code_done": "Erledigt, ich habe den Code notiert",
        "save_title": "Suche für später speichern",
        "save_text": "Gespeichert werden nur die vier Antworten oben – kein Name, keine Gesundheitsdaten. Nach 30 "
                     "Tagen ohne Nutzung wird die Suche automatisch gelöscht.",
        "save": "Speichern",
        "reach_50": "im Umkreis von etwa 50 km um {city}",
        "reach_150": "im Umkreis von etwa 150 km um {city}",
        "reach_country": "in ganz Deutschland",
        "reach_abroad": "im Umkreis von etwa 1.000 km um {city}, auch im Ausland",
        "travel_up_to_50_km": "Bis etwa 1 Stunde (ca. 50 km)",
        "travel_up_to_150_km": "Bis etwa 2 Stunden (ca. 150 km)",
        "travel_whole_country": "Überall in Deutschland",
        "travel_other_countries_too": "Auch im Ausland",
        "travel_not_sure": "Weiß ich noch nicht",
        "server_down": "Der Server antwortet gerade nicht. Bitte versuchen Sie es in einer Minute noch einmal.",
        "error": "Etwas ist schiefgelaufen (Fehler {code}). Bitte versuchen Sie es noch einmal.",
        "col_summary": "Worum es in der Studie geht",
        "col_type": "Behandlung",
        "col_distance": "Entfernung",
        "col_place": "Ort",
        "col_updated": "Stand",
        "treatment_short": "Neue Behandlung",
        "observational_short": "Behandlung bleibt gleich",
        "distance_help": "Luftlinie von der gewählten Stadt bis zur nächsten teilnehmenden Klinik.",
        "click_row": "Klicken Sie auf eine Zeile für Details, die Seite im Register und eine Karte.",
        "ask_team": "Fragen Sie das Studienteam, wie oft Termine anstehen und ob Fahrtkosten übernommen werden.",
        "fetched": "Registerdaten abgerufen: {when}",
        "col_ctype": "Krebs-Typ",
        "col_stage": "Stadium",
        "col_prior": "Vorbehandlung",
        "type_all": "Alle Typen",
        "type_only": "Nur {types}",
        "type_or": " / ",
        "t_hr": "HR+",
        "t_her2": "HER2+",
        "t_tnbc": "Triple-negativ",
        "stage_any": "Alle Stadien",
        "stage_early": "Nur früh",
        "stage_advanced": "Nur fortgeschritten",
        "prior_any": "Mit oder ohne",
        "prior_untreated": "Nur ohne",
        "prior_treated": "Nur nach Behandlung",
        "medical_label": "Aus dem Befund (freiwillig, wird nicht gespeichert)",
        "f_any": "Alle / weiß nicht",
        "opt_early": "Früh (nicht gestreut)",
        "opt_advanced": "Fortgeschritten (gestreut)",
        "opt_untreated": "Noch nicht behandelt",
        "opt_treated": "Schon behandelt",
        "type_help": "Der Typ steht im Befund der Gewebeprobe (Pathologiebefund).",
        "stage_help": "Fortgeschritten heißt: Der Krebs hat sich in andere Körperteile ausgebreitet.",
        "prior_help": "Gemeint ist eine Behandlung dieses Krebses, z. B. Operation, Bestrahlung oder Medikamente.",
        "facets_note": "Krebs-Typ, Stadium und Vorbehandlung hat eine KI aus den Studienregeln gelesen. Ob eine "
                       "Teilnahme möglich ist, prüft das Studienteam.",
        "chip_city": "Stadt",
        "reset_all": "Alle Filter zurücksetzen",
        "who": "Für Menschen mit Krebs und ihre Angehörigen.",
        "narrow": "Suche eingrenzen",
        "cancer_type": "Krebsart",
        "cancer_breast": "Brustkrebs",
        "cancer_help": "Zurzeit nur Brustkrebs. Weitere Krebsarten folgen.",
        "what_is": "Was ist eine klinische Studie?",
        "what_is_text": "Ein sorgfältig geplanter und streng überwachter Weg, neue Behandlungen zu prüfen. Fast alle "
                        "heutigen Krebstherapien wurden so entwickelt.",
        "what_is_points": "- **Geprüft und genehmigt:** Eine unabhängige Ethikkommission prüft jede Studie vorab, bei "
                          "Arzneimitteln zusätzlich eine Bundesbehörde.\n"
                          "- **Abgesichert:** Bei Arzneimittelstudien sind alle Teilnehmenden über eine "
                          "Studienversicherung geschützt.\n"
                          "- **Gut versorgt:** In Behandlungsstudien zu Krebs erhalten Teilnehmende in der Regel "
                          "mindestens die übliche Standardbehandlung.\n"
                          "- **Ihre Entscheidung:** Ausführliche Aufklärung vorab, freie Entscheidung, Ausstieg "
                          "jederzeit ohne Nachteile.",
        "next_step": "Nächster Schritt: mit dem Behandlungsteam besprechen",
        "col_number": "Nr.",
        "study_n": "Studie {n}",
        "registry_nr": "Registernummer {nct}",
        "lead": "**Für Menschen mit Brustkrebs und ihre Angehörigen.**",
        "gain_title": "Was eine Studienteilnahme bringen kann:",
        "gains": "- **Neue Behandlungen**, oft bevor sie allgemein verfügbar sind\n"
                 "- **Häufigere Kontrollen**: Veränderungen fallen früher auf\n"
                 "- **Erfahrene Fachzentren**\n"
                 "- **Immer freiwillig**: Ein Ausstieg ist jederzeit ohne Nachteile möglich",
        "sorted": "Sortiert nach Entfernung",
        "all_ages": "Alle Altersgruppen",
        "all_cities": "Ganz Deutschland",
        "city_first": "Erst Stadt wählen",
        "in_germany": "in Deutschland",
        "newest_first": "Neueste Einträge zuerst",
        "save_needs_all": "Zum Speichern bitte alle vier Suchkriterien wählen.",
        "photo_credit": "Foto: Vitaly Gariev / Unsplash",
        "step1": "Suchkriterien",
        "open_saved": "Sie haben einen Code? Gespeicherte Suche öffnen",
        "step2": "Offene Studien in Ihrer Nähe",
        "step2_wait": "Die Studien erscheinen hier, sobald alle vier Fragen beantwortet sind.",
        "step3": "Mit dem Behandlungsteam besprechen",
        "step3_text": "Ärztinnen und Ärzte kennen die persönliche Situation und helfen bei der Entscheidung, nach "
                      "welchen Studien Sie fragen möchten. Diese Seite ersetzt keine ärztliche Beratung.",
        "how_who_title": "Für wen",
        "how_who": "Für Menschen mit Brustkrebs und ihre Angehörigen.",
        "how_gain_title": "Was eine Studie bieten kann",
        "how_gain": "Zugang zu neuen Behandlungen und eine engmaschige ärztliche Betreuung.",
        "how_steps_title": "So funktioniert es",
        "how_steps": "Vier Fragen beantworten, offene Studien in Ihrer Nähe sehen, mit dem Behandlungsteam besprechen.",
        "how_note": "Diese Seite ersetzt keine ärztliche Beratung. Ob eine Teilnahme infrage kommt, klärt das "
                    "Behandlungsteam.",
        "questions_title": "Vier kurze Fragen",
        "found_count": "{total} offene Studien",
        "found_where": "{reach} · sortiert nach Entfernung",
        "table_note": "Klicken Sie auf eine Zeile für Details, die Seite im Register und eine Karte. Die "
                      "Kurzbeschreibungen erstellt eine KI aus dem offiziellen Studientext.",
        "doctor_plain": "**Besprechen Sie die Liste mit dem Behandlungsteam.** Ärztinnen und Ärzte kennen die "
                        "persönliche Situation und helfen bei der Entscheidung, nach welchen Studien Sie fragen "
                        "möchten. Diese Seite ersetzt keine ärztliche Beratung.",
        "trust_plain": "Daten aus [ClinicalTrials.gov](https://clinicaltrials.gov), dem öffentlichen Studienregister "
                       "der US-amerikanischen National Institutes of Health · Ohne Namen, ohne Konto · Unabhängig "
                       "und kostenlos",
    },
}

# German names for the cities whose English name differs (the API keeps the English name as the value).
CITY_NAMES_DE = {"Munich": "München", "Cologne": "Köln", "Nuremberg": "Nürnberg", "Hanover": "Hannover"}
MONTHS_DE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
             "November", "Dezember"]

# Both languages must have exactly the same keys, or a text would be missing on screen.
assert TEXTS["en"].keys() == TEXTS["de"].keys(), set(TEXTS["en"]) ^ set(TEXTS["de"])
