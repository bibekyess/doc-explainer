# Catalog: poses, moods, hair, icons

Use these exact names in storyboard.json. Characters are Open Peeps (CC0); icons are Tabler Icons (MIT).

## Poses (`pose`)

| name | what it shows |
|---|---|
| `explain` | open hand gesture, mid-explanation |
| `point` | index finger raised (idea / 'listen') |
| `point_side` | pointing sideways |
| `coffee` | holding a mug |
| `laptop` | typing on a laptop |
| `phone` | looking at a phone / note |
| `arms_crossed` | arms crossed (sceptical, firm) |
| `shrug` | both palms up (unsure / 'who knows') |
| `gaming` | holding a game controller |
| `stand` | plain t-shirt, arms down |
| `shirt` | button shirt |
| `pocket_shirt` | shirt with pocket |
| `hoodie` | hoodie |
| `turtleneck` | turtleneck |
| `dress` | dress |
| `jacket` | open jacket |
| `blazer` | blazer |
| `striped` | striped tee, hand gesture |
| `polo` | polo sweater |
| `coat` | shirt + coat |

## Moods (`mood`)

The eyes come from the mood face and never change while talking. Only the mouth area switches to the talking mouth, in time with the voice. Characters with round pupils blink every 3–5 s.

| mood | eyes + closed mouth | talking mouth from |
|---|---|---|
| `calm` | Calm | Explaining |
| `happy` | Smile | Explaining |
| `excited` | BigSmile | Explaining |
| `worried` | Concerned | ConcernedFear |
| `thinking` | Suspicious | Explaining |
| `serious` | Serious | Explaining |
| `angry` | Angry | Rage |
| `sad` | Solemn | ConcernedFear |
| `surprised` | Awe | Awe |
| `cheeky` | Cheeky | Explaining |
| `tired` | Tired | Explaining |
| `love` | Cute | LoveGrinTeeth |

## Hair (`cast.<id>.hair`)

`Afro`, `Bald`, `Bangs`, `BangsTwo`, `BantuKnots`, `Beanie`, `Bear`, `Bun`, `BunClip`, `BunKnots`, `BunTwo`, `ColorBun`, `ColorMedium`, `Cornrows`, `CornrowsLight`, `DocOne`, `DocThree`, `DocTwo`, `DreadsOne`, `DreadsTwo`, `FlatTop`, `FlatTopLong`, `GrayShort`, `HatHip`, `Hijab`, `LongAfro`, `LongBangs`, `LongCurly`, `LongHair`, `MediumBangs`, `MediumBangsColor`, `MediumBangsOne`, `MediumOne`, `MediumStraight`, `MediumThree`, `MediumTwo`, `Mohawk`, `MohawkKnots`, `NoHairThree`, `NoHairTwo`, `Pomp`, `Shaved`, `ShavedOne`, `ShavedThree`, `ShortFive`, `ShortFour`, `ShortOne`, `ShortThree`, `ShortTwo`, `Turban`, `Twists`, `TwistsTwo`, `Wavy`

Optional cast extras: `beard` (FullMedium, Full, GoateeFull, Chin, MustacheThin, ...), `accessory` (Glasses, GlassesTwo ... GlassesSix, Sunglasses, SunglassesTwo, Eyepatch), `skin` (hex, default white to match the sketch look), `cloth` (hex, clothing tint).

## Icons (`icon`, `reaction`, step/branch icons)

All 5750 Tabler outline icons work (filled ones too). Every name below exists; for anything else search with `python3 scripts/icons.py <word>` instead of guessing. An unknown name renders as a "?" and the build prints the closest names.

- **Ideas & thinking:** `bulb`, `brain`, `puzzle`, `target`, `rocket`, `sparkles`, `question-mark`, `exclamation-mark`, `search`, `eye`, `key`, `lock`, `lock-open`, `bolt`, `flame`, `star`, `crown`, `trophy`, `award`, `medal`, `focus-2`, `compass`, `zoom-in`
- **People & talk:** `user`, `users`, `user-check`, `user-x`, `user-plus`, `user-circle`, `friends`, `users-group`, `man`, `woman`, `baby-carriage`, `mood-kid`, `old`, `accessible`, `message`, `messages`, `message-circle`, `message-dots`, `speakerphone`, `mood-smile`, `mood-sad`, `mood-happy`, `mood-confuzed`, `mood-angry`, `heart`, `thumb-up`, `thumb-down`, `hand-stop`, `hand-click`, `ear`, `microphone`, `heart-handshake`
- **Nature & weather:** `sun`, `moon`, `cloud`, `cloud-rain`, `cloud-snow`, `cloud-storm`, `cloud-fog`, `storm`, `snowflake`, `temperature`, `temperature-sun`, `temperature-snow`, `wind`, `tornado`, `rainbow`, `umbrella`, `droplet`, `droplets`, `waves-3-up`, `ripple`, `wave-sine`, `mountain`, `volcano`, `tree`, `trees`, `leaf`, `plant`, `flower`, `seeding`, `cactus`, `feather`, `sunrise`, `sunset`, `world`, `globe`, `flame`, `campfire`
- **Science & health:** `atom`, `flask`, `flask-2`, `microscope`, `dna`, `dna-2`, `test-pipe`, `virus`, `pill`, `vaccine`, `stethoscope`, `heartbeat`, `activity`, `first-aid-kit`, `planet`, `telescope`, `magnet`, `math`, `math-function`, `ruler-measure`, `scale`
- **Animals & food:** `paw`, `dog`, `cat`, `fish`, `bug`, `butterfly`, `apple`, `carrot`, `pizza`, `coffee`, `cup`, `glass`, `bread`, `egg`, `cheese`, `salad`
- **Business & money:** `coin`, `coins`, `cash`, `credit-card`, `wallet`, `pig-money`, `receipt`, `shopping-cart`, `shopping-bag`, `building-store`, `briefcase`, `chart-line`, `chart-bar`, `chart-pie`, `chart-arrows-vertical`, `trending-up`, `trending-down`, `report-money`, `businessplan`, `presentation`, `building`, `building-bank`, `calculator`, `currency-dollar`, `currency-won`, `currency-euro`, `tax`, `discount`, `tag`
- **Documents & work:** `file`, `file-text`, `file-description`, `files`, `folder`, `folder-open`, `clipboard`, `clipboard-check`, `clipboard-list`, `notes`, `note`, `checklist`, `list-check`, `list-numbers`, `forms`, `signature`, `writing`, `pencil`, `edit`, `eraser`, `printer`, `archive`, `inbox`, `send`, `mail`, `mail-opened`, `paperclip`, `bookmark`, `table`, `layout-dashboard`, `file-type-pdf`, `file-spreadsheet`
- **Tech & product:** `device-laptop`, `device-desktop`, `device-mobile`, `device-tablet`, `code`, `terminal-2`, `database`, `server`, `wifi`, `settings`, `adjustments`, `tool`, `tools`, `robot`, `api`, `app-window`, `browser`, `bell`, `link`, `download`, `upload`, `cpu`, `plug`, `battery-charging`, `lock-access`, `shield-lock`, `fingerprint`, `qrcode`, `camera`, `photo`, `video`, `player-play`, `brand-github`
- **Arrows & flow:** `arrow-right`, `arrow-left`, `arrow-up`, `arrow-down`, `arrow-up-right`, `arrow-back-up`, `arrow-forward-up`, `arrows-exchange`, `arrows-left-right`, `arrows-shuffle`, `arrows-split`, `arrows-join`, `arrow-loop-right`, `refresh`, `repeat`, `recycle`, `rotate-clockwise`, `switch-horizontal`, `chevron-right`, `player-skip-forward`, `git-branch`, `git-merge`, `route`, `sitemap`, `hierarchy`
- **Time & status:** `clock`, `calendar`, `calendar-event`, `hourglass`, `alarm`, `history`, `stopwatch`, `timeline`, `flag`, `circle-check`, `circle-x`, `check`, `x`, `ban`, `alert-triangle`, `alert-circle`, `info-circle`, `help-circle`, `shield`, `shield-check`, `loader`, `progress`
- **Places & travel:** `home`, `building-skyscraper`, `building-factory`, `building-hospital`, `school`, `map`, `map-pin`, `location`, `road`, `car`, `bus`, `train`, `plane`, `ship`, `bike`, `walk`, `luggage`, `tent`, `beach`
- **Learning & life:** `book`, `books`, `notebook`, `certificate`, `backpack`, `palette`, `brush`, `music`, `headphones`, `gift`, `cake`, `balloon`, `ball-football`, `crystal-ball`, `sofa`, `bed`, `shirt`

Naming patterns: variants add a suffix (`cloud-rain`, `user-check`, `file-text`, `arrow-up-right`); `-off` crosses an icon out (`wifi-off`); plurals are separate icons (`droplet` / `droplets`, `tree` / `trees`).

Colours for icons/text: `ink`, `red`, `green`, `blue`, `yellow`, `grey`, or any `#rrggbb`.
