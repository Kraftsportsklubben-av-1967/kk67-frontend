# KK67 - Website

This is the source code for the KK-67 website (currently in development).

<br >

![TypeScript](https://img.shields.io/badge/typescript-%23007ACC.svg?style=for-the-badge&logo=typescript&logoColor=white)
![Vue.js](https://img.shields.io/badge/vuejs-%2335495e.svg?style=for-the-badge&logo=vuedotjs&logoColor=%234FC08D)
![Vite](https://img.shields.io/badge/Vite-B73BFE?style=for-the-badge&logo=vite&logoColor=FFD62E)
![Yarn](https://img.shields.io/badge/yarn-%232C8EBB.svg?style=for-the-badge&logo=yarn&logoColor=white)
![TailwindCSS](https://img.shields.io/badge/Tailwind_CSS-38B2AC?style=for-the-badge&logo=tailwind-css&logoColor=white)

## Website Concept:

A concept draft has been approved by KK-67 leader, **Jostein Fiveltun**.

Our aim is to develop a website that matches the concept draft provided [**here**](./design/)

![front.png](assets/front.png)

![location.png](assets/location.png)

![photos.png](assets/photos.png)

<br >

# Get started

## Recommended IDE Setup

- [VSCode](https://code.visualstudio.com/) + [Volar](https://marketplace.visualstudio.com/items?itemName=johnsoncodehk.volar)

## Contribute

This website is maintained by [**Marius Arhaug**](https://www.github.com/MariusArhaug).

To contribute to this project, follow the guidelines described in the [CONTRIBUTING.md](./CONTRIBUTING.md)

## Production CI

The **Frontend CI and deployment** workflow runs **only when requested manually**
via `workflow_dispatch`. Pull requests, merges and direct pushes **do not run CI
or deploy**. A manual run on Ubuntu runs uploader regressions, `yarn test` and
`yarn build` before uploading. Production uploads require selecting `master`;
selecting another branch runs checks only, without production FTP credentials
or the Google Maps key. The separate, explicit `publish_statistics` option
uploads only statistics media from the selected branch; it never deploys the
frontend. See [Statistics books](#statistics-books).

To deploy, open **Actions > Frontend CI and deployment > Run workflow**, select
`master`, and run the workflow, or use:

```sh
gh workflow run deploy-frontend.yml --repo Kraftsportsklubben-av-1967/kk67-frontend --ref master
```

The workflow checks out only this repository and uploads directly from the runner
using `scripts\upload-frontend.ps1` and `scripts\ftps.psm1`. It does not retain
an Actions build artifact or fetch a separate deployment controller. Statistics-only
runs download the pinned public PDF release, not the private statistics source repo.

Configure these repository secrets under **Settings > Secrets and variables >
Actions**: `FTP_USERNAME`, `FTP_PASSWORD`, and `VITE_GOOGLE_API_KEY`. Missing
production secrets stop deployment. Do not commit a `.env` file.

The destination is `ftp.c9ry3m6by.service.one`, directory `webroots/r1058728`.
Production frontend and statistics-only deployments share a concurrency group;
a newer run does not cancel an active upload.
The uploader never deletes remote files, preserving server routing configuration
and separately uploaded media. Uploads are not atomic and have no automatic rollback.

CI skips unchanged images by comparing SHA-256 hashes with
`.kk67-image-state.json` in the FTP destination. The first run uploads all images
to establish this state; later runs upload only new or changed images, including
same-size replacements. HTML, JavaScript, CSS and other files still upload normally,
with `index.html` last. No images are deleted.

Missing, interrupted or invalid image state triggers a reported full image upload.
FTP authentication, TLS and network errors still stop deployment. The state file
contains image paths and hashes, never credentials. Do not overlap manual uploads
with CI: state tracking assumes one writer.

Uploader regressions run with Python 3 and PowerShell 7:

```powershell
python -m unittest discover -s tests -p "test_*.py"
```

### Local FTPS deployment

Use PowerShell 7 on Windows or Linux, Node.js 20.12 or newer, Yarn, and native
`curl` with FTPS support. To choose between installations, put the intended
executable's directory first on `PATH`.

From this repository, preview without connecting or reading credentials:

```powershell
pwsh -File .\scripts\upload-frontend.ps1 -WhatIf
```

Remove `-WhatIf` to build and upload, or add `-SkipBuild` to reuse `dist`.
An explicit `-Credential` takes precedence. Otherwise, the uploader reads
`FTP_USERNAME` and `FTP_PASSWORD` from this repository's ignored `.env`, then
prompts securely if both are absent. A partial pair fails before connecting.
Never prefix FTP secrets with `VITE_`.

To keep credentials in a separate private file, including an existing
Docker-root `.env`, pass `-EnvFilePath` to that file. No password copy is needed.
An explicitly selected missing file fails unless `-Credential` is supplied.
`-WhatIf` never reads that file or connects. Local saved passwords remain
plaintext; keep the file private and outside build output.

Add `-SkipUnchangedImages` for the same incremental image behavior as CI. Omit it
to force a full image upload and refresh the baseline, for example after manually
changing or deleting remote images. `-WhatIf` never reads remote state, so its
file count is an upper bound rather than an exact incremental-upload count.

## Statistics books

The public `/statistikk` route is linked from desktop and mobile navigation.
It reads `/public/stats/index.json`, lists the main-lifters book and almanac,
and loads a browser-native PDF reader only after **Les på siden** is selected.
Direct open/download links stay available, including on mobile browsers that
cannot embed PDFs. Missing or invalid catalogs show an error and retry button.
The main-book card explains that its competition/activity and historical focus
is not a ranking of members' importance to the club.

The catalog and unchanged PDFs come from `kk67-stats export-web` in the
[lifter-stats repository](https://github.com/Kraftsportsklubben-av-1967/kk67-lifter-stats).
`statistics-release.json` pins the public frontend release and its catalog SHA-256,
and records the upstream revision and frozen edition. The current source is
`kk67-lifter-stats/main` at `f69dba7f471dd07e955208ef849b27ee1c01ce08`,
edition `2026-12-01-bod-print-2`: **Hovedløftere, 299 pages**, and **Almanakk,
3,490 pages**. These are the original screen PDFs, not the print drafts. Their
results run through 1 December 2026; this update does not collect newer results.
Only the catalog and its PDFs are public release assets, never private analysis
datasets, source journals or the source repository.

The version 1 catalog contains `edition` (ISO date) and `reports`, whose entries
have `id` (`main` or `history`), `title`, `path`, `page_count`, `size_bytes` and
`sha256`. PDF paths are relative to `/public/stats/`, with the edition date
and content hash identifying the exact published bytes. No analysis datasets
are needed in the frontend or PHP backend.

Annual editions add compatible version 1 fields: `edition_year`, reviewed
plain-text `highlights`, an `archive` of earlier edition records, and an optional
`next_edition_year`. An edition record has the same date, year, reports and
highlights fields as the current edition. Archive years must be distinct and
older than the current year. Selecting a year switches its books and update notes
and closes the old reader. A planned year has no PDF links or invented release date.
Year navigation uses the same responsive sidebar layout as `/about`: beside the
books on desktop and above them on smaller screens. New editions appear from the
catalog without adding hardcoded future years.
Older catalogs still show their books, using the edition date's year as the label,
without inventing update notes or a next-release announcement.

Use `--previous-catalog` on the next `export-web` run to preserve the annual archive.
The exporter makes a self-contained bundle, verifying and copying all referenced
old PDFs. Same-year corrections stay within that annual edition. Add only reviewed
major changes with repeated `--update-note` options; an empty list means no notes
have been supplied, not that nothing changed.

For local preview, install dependencies, then download the pinned public release:

```sh
yarn stats:prepare
yarn build
yarn preview
```

`stats:prepare` uses the same catalog parser as the reader and checks the pinned
catalog hash plus every PDF's hash, size and header. It stages all downloads before
replacing the local catalog, retains older PDF files, and fails rather than
silently keeping a stale bundle. The generated `assets/public/stats` directory
remains Git-ignored. An ordinary clean frontend build/deployment still has no
books and does not replace separately published statistics.

To publish this release with the existing **Frontend CI and deployment** action,
select the reviewed branch and enable **publish_statistics**, or run:

```sh
gh workflow run deploy-frontend.yml --repo Kraftsportsklubben-av-1967/kk67-frontend --ref master -f publish_statistics=true
```

Before the reader PR is merged, use its branch in place of `master`. This explicit
mode runs the regressions and build, downloads the pinned bundle without a private
repository token, and checks the live catalog for newer editions or archives that
would be lost. It uses the existing `FTP_USERNAME` and `FTP_PASSWORD` secrets to
upload only `public/stats`, PDFs first and `index.json` last. It does not need a
Maps key or deploy the reader's frontend code. Production frontend and statistics
uploads cannot overlap. Afterwards it verifies the exact live catalog, PDF hashes,
`application/pdf` responses and byte-range requests. A failed upload or read-back
fails the workflow; already uploaded files are not rolled back.

To recheck an installed bundle against the live host, run `yarn stats:verify`.

For a future update, select the newest reviewed screen PDFs on upstream `main`
and export to a new directory, retaining `--previous-catalog` as described above.
The current release was exported with:

```powershell
uv run --frozen kk67-stats export-web `
  --main-pdf editions/2026-12-01-bod-print-2/kk67-main-lifters.pdf `
  --almanac-pdf editions/2026-12-01-bod-print-2/kk67-almanac.pdf `
  --edition-date 2026-12-01 --edition-year 2026 --next-edition-year 2027 `
  --update-note "Oppdatert til bokutgaven fra 1. desember 2026, med resultater til og med denne datoen." `
  --output reports/web-2026-12-01
```

Create a new frontend GitHub release with `index.json` and every referenced
content-hashed PDF as flat release assets. Never replace assets in an existing
release. Update `statistics-release.json` with its tag, the SHA-256 of the exact
catalog bytes, and the upstream source revision/edition, then prepare and review
the bundle before explicitly publishing it. The importer reconstructs the catalog's
dated folders. Private input files must not be added to the release.

To preview a separate media upload without reading credentials or connecting:

```powershell
Import-Module .\scripts\ftps.psm1
Send-FtpsDirectory -SourcePath .\assets\public\stats -FtpHost ftp.c9ry3m6by.service.one -RemotePath webroots/r1058728/public/stats -PublishLast index.json -WhatIf
```

An actual upload needs a separate explicit deployment decision and credentials,
as described above. Publish PDFs first and `index.json` last, retaining old PDFs.
Do not overlap this upload with a full frontend deployment. Publication is not
atomic; verify the catalog and both PDF URLs afterwards. Each PDF must return
`application/pdf`, not the SPA's HTML fallback, and support byte-range requests.
The existing Apache routing already leaves real static files untouched.

## Available Scripts

In the project directory, you can run:

```sh
$ yarn install
```

Installs the nessesary dependencies defined in [package.json](package.json)

```sh
$ yarn dev
```

Runs the app in the development mode.\
Open [**http://localhost:3000**](http://localhost:3000) to view it in the browser.

The page will reload if you make edits.\
You will also see any lint errors in the console.

```sh
$ yarn dev:host
```

Runs the app in development mode and also hosts the localhost to your local network. Allowing you to view the website from other computers or even phones! The terminal will provide ip addresses for you to use.

<br >

```sh
$ yarn build
```

Transpile `TypeScript` into `JavaScript` and check for build errors.

```sh
yarn preview
```

Previews the built package as if it were to be deployed.

## Font loading

If text changes after opening a map, check the global Roboto stylesheet in
[index.html](index.html). It must include the full 100-900 weight range; otherwise
Google Maps can add missing weights and change typography on other pages.

## Page layout

Navigation and route content share 32px side gutters inside the responsive
container. If a page looks narrower or its edges no longer align with the navbar,
check for extra outer widths or margins in that view; the shared wrappers in
`App.vue` and `Header.vue` already provide them. Homepage feed cards below 768px
and gallery images below 640px intentionally reach the viewport edges.

The homepage photo shares these gutters and uses a centred crop rather than
stretching; its responsive height stays unchanged.

## NM 2027

The `/nm` route is available from both navigation menus. Desktop navigation stays
on one row, switching to the hamburger menu at 1230px and below, or whenever the
row cannot fit within the content margins. Homepage navigation sits on a solid
black strip above the photo; other pages keep their light headers.

Event dates, venue and media settings live in `src/constants/nm.ts`. The four large
cards show full 24-hour days remaining; the smaller red-on-black cards show the
remaining hours, minutes and seconds. All digits stop at zero when the target is reached.

Until the event start time is confirmed, `countdownAt` is midnight on 19 June
2027 in Oslo (`2027-06-19T00:00:00+02:00`), not an announced lifting time.
Use an ISO timestamp with an explicit UTC offset when updating it. This combined
countdown replaces the earlier calendar-day count, so its day number can be one
lower while the smaller clock shows the rest of the day.

The official NM logo is bundled at `assets/public/logo/nm-2027-logo.png` and shown
in the hero. It is included in normal builds and needs no separate manual upload.

The location section offers walking and driving routes from Quality Hotel Prinsen
to Studentersamfundet. Addresses are in the event settings. Routes come from
Google Maps; the external directions link works independently of the embedded map.

The temporary video is a local copy of **KK Final Draft.mp4**, played with native
browser controls. Put it at `assets/public/videos/nm-2027-promo.mp4`; this exact
file is Git-ignored and must not be committed. Its URL, configured by `mp4Url`, is
`/public/videos/nm-2027-promo.mp4`.

For deployment, upload the MP4 separately to `public/videos/nm-2027-promo.mp4`
under the website's document root. A build from a clean clone does not contain it.
A local build with the file present copies it to `dist/public/videos/`.
If the player reports that the video could not load, check that the URL serves
the MP4, not the SPA's HTML fallback.

Set `youtubeVideoId` to an 11-character YouTube video ID once it is published there.
YouTube automatically replaces the local player and stops requesting the MP4.
Its privacy-enhanced player loads only after the visitor activates “Last inn video”.
The local player preloads metadata without autoplay. If both `youtubeVideoId` and
`mp4Url` are `null`, the page shows “Video kommer”.

Run `yarn test` for the focused regressions and `yarn build` for type-checking and
the production build.

## Google Maps

Both the club location map and the NM route use the existing `VITE_GOOGLE_API_KEY`
from the frontend `.env`. Never commit this file or the key. Restart Vite or rebuild
after changing environment settings.

Both maps use `AdvancedMarkerElement` with the shared JavaScript map ID in
`src/utils/googleMaps.ts`. The map ID is public styling/configuration, not an API
key. The club-logo marker remains clickable; the NM markers identify the hotel
and arena. Google requires a valid JavaScript map ID for advanced markers.

If the console reports `RefererNotAllowedMapError`, open the existing key in
[Google Cloud credentials](https://console.cloud.google.com/apis/credentials) and
add the site's origin to its allowed websites. For this Docker preview, use
`http://localhost:3000/*`. Keep existing production restrictions; do not replace
them with an unrestricted wildcard. Reload the page after the change has propagated.

The NM route also requires **Routes API** to be enabled in the same project and
allowed in the key's API restrictions, alongside **Maps JavaScript API**. It uses
the current Routes library, not Directions API (Legacy). Google usage pricing applies.
If the map loads but directions fail, check those service restrictions and the
browser console. Authentication, network and route errors are shown on the page
instead of leaving an unexplained blank map.
