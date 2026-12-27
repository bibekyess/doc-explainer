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

All 5579 Tabler outline icons work. Search them: `python3 scripts/icons.py <word>`. Common picks:

- **Ideas & thinking:** `bulb`, `brain`, `puzzle`, `target`, `rocket`, `sparkles`, `question-mark`, `exclamation-mark`, `search`, `eye`, `key`, `lock`, `bolt`, `flame`, `star`, `crown`, `trophy`, `award`, `medal`
- **People & talk:** `user`, `users`, `user-check`, `user-x`, `friends`, `message`, `messages`, `message-circle`, `speakerphone`, `mood-smile`, `mood-sad`, `mood-happy`, `heart`, `thumb-up`, `thumb-down`, `hand-stop`, `ear`, `microphone`
- **Business & money:** `coin`, `cash`, `credit-card`, `wallet`, `pig-money`, `receipt`, `shopping-cart`, `building-store`, `briefcase`, `chart-line`, `chart-bar`, `chart-pie`, `trending-up`, `trending-down`, `report-money`, `scale`, `calculator`, `businessplan`, `presentation`, `building`
- **Time & process:** `clock`, `calendar`, `hourglass`, `alarm`, `history`, `refresh`, `repeat`, `arrows-shuffle`, `route`, `map`, `flag`, `checklist`, `list-check`, `circle-check`, `circle-x`, `ban`, `alert-triangle`, `shield`, `shield-check`
- **Tech & product:** `device-laptop`, `device-mobile`, `code`, `database`, `cloud`, `server`, `world`, `wifi`, `settings`, `tool`, `tools`, `robot`, `api`, `app-window`, `bug`, `mail`, `bell`, `link`, `download`, `upload`
- **Life & things:** `home`, `school`, `book`, `books`, `notebook`, `pencil`, `coffee`, `pizza`, `apple`, `car`, `bike`, `plane`, `leaf`, `plant`, `sun`, `moon`, `umbrella`, `gift`, `music`, `camera`, `crystal-ball`, `mountain`, `fish`, `paw`

Colours for icons/text: `ink`, `red`, `green`, `blue`, `yellow`, `grey`, or any `#rrggbb`.
