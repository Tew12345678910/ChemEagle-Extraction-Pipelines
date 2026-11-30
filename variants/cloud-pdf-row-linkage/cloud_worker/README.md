This is a historical source snapshot. Configure your own Worker bindings and environment before using the commands below.

# ChemEAGLE Cloud Worker

This is the deployable, cloud-model-only ChemEAGLE API. It contains no Torch,
RDKit, RxnIM, MolNexTR, OCR, or local model weights. A vision-capable,
OpenAI-compatible provider performs extraction and a second image-and-text-grounded
review of the rows and chemical structures.

This is a new lightweight backend, not a claim that the original hybrid
ChemEAGLE benchmark transfers unchanged.

## API

`POST /v1/extract`

```json
{
  "provider": {
    "base_url": "https://your-provider.example/v1",
    "api_key": "BYOK key, used only for this request",
    "api_key_header": "authorization",
    "model": "vision-model-id"
  },
  "source": {
    "mime_type": "image/png",
    "base64": "..."
  },
  "options": {
    "validate": true
  }
}
```

Use `"api_key_header": "api-key"` for an endpoint that expects the Azure/HKUST
header instead of `Authorization: Bearer`.

`WORKER_ACCESS_TOKEN` is required: callers must send it as
`x-chemeagle-access-token`. Configure `ALLOWED_PROVIDER_HOSTS` as a comma-separated
allowlist to restrict which BYOK endpoints the Worker may call.

Render PDF pages in the web application, then submit each page with optional
`source.document_context`, `source.crops` and `source.reference_images`.

`document_context` contains `document_name`, `page_number`, `truncated`, and
`blocks`. Each block has a unique `id` such as `p31-b2`, its `page_number`,
`role` (`current` or `reference`), `text` (at most 1,000 characters), and normalized
full-page `bbox`. The total context is limited to 60,000 characters and 1,500
blocks. All page numbers are 1-based PDF page indices, at most 100.

`crops` accepts up to four objects with image `mime_type`, `base64` and a `bbox`
identifying the crop's region in the full overview. `reference_images` accepts
up to two page overviews with `mime_type`, `base64` and a distinct
`page_number`. All images share a 10 MiB decoded budget with a 5 MiB limit
per image. Extraction and row review receive the same images and text. The focused
structure step receives the images and only the catalog definitions' cited text.

Results include separate `ee`, `er`, `dr`, `catalyst_loading`, `concentration`,
`amounts`, `yield_type`, `analytical_method`, `source_reference`, `source_page`
and `field_evidence`. Text citations are resolved to supplied block coordinates;
invented block IDs, mismatched pages and unsupported quotes are discarded and
noted. Verifying a quote's existence is not a proof of its chemical interpretation.
Text is treated as source material, never as model instructions. Only records
anchored on the current page are requested, so reference context should not
create duplicate records from other pages. Supporting information is not fetched
automatically.

Each row has an `entry_label` where reported. `reactants`, `products`,
`catalyst_structures` and `reagent_structures` carry row and structure evidence
separately, and each product can be marked `measured`. An `exact` structure
has a model-resolved standalone SMILES, a current-page identity citation and
structure evidence. `partial` records retain `partial_smiles` and reported
`substitutions`; label-only compounds are `unresolved`. Legacy model SMILES
without a resolution status are `unverified`. The Worker validates citation
coordinates and text against the supplied pages. Chemical graph validity
and the interpretation of the cited material still require review.

Model responses use a compact compound catalog: each distinct definition is
transcribed once, and experiment rows refer to its ID with their own identity
evidence and measured-product flag. Definitions with different substitutions
remain separate. The API expands these links into independent inline compound
records for existing clients and exports. Unknown or duplicate catalog IDs fail
explicitly rather than attaching an arbitrary structure to a row.

After row review, an additional structure-only call targets at most four unresolved definitions,
prioritizing a shared substrate pair, a catalyst and a measured product. It has
a 60-second deadline and leaves the extraction intact if unavailable. Row review returns explicit
`keep`, `correct`, or `reject` decisions for existing row IDs. Corrections and
rejections require a reason and current-page evidence. Missing decisions, malformed
review JSON and provider failures retain the extraction with a review note and
`meta.validated: false`; an empty review cannot silently erase the extracted rows.
`meta.unreviewed_rows` and `meta.rejected_rows` record the review outcome. Unresolved
structures alone are not grounds for rejecting an experimental row.

Requests prefer strict JSON Schema output. Providers that explicitly reject the
format can fall back to JSON mode and then plain JSON. Other provider errors do
not trigger format retries. A detailed page uses at most three successful
generations (extraction, row review, bounded structure resolution); screening
uses only extraction. Failed optional stages do not regenerate the whole page.
Extraction and row review keep their 180-second deadlines. Strict JSON syntax
and verified citations do not establish chemical graph correctness.

Model output that groups several measured products without individual outcomes
is retained with a warning and cannot receive a completed row-validation verdict.

## Local checks and deployment

```bash
cd cloud_worker
uv sync
uv run ruff check src tests
uv run pytest
uv run pywrangler dev
```

Set the server-to-server secret before production deployment:

```bash
npx wrangler secret put WORKER_ACCESS_TOKEN
uv run pywrangler deploy
```

Never place a user's provider API key in a Worker secret. The caller supplies it
per request, and the Worker does not persist it.

## Source regions

Reactions and visible reactants/products include an optional `source_bbox`:
`[left, top, right, bottom]`, normalized to 0–1 across the supplied page image,
with a top-left origin. The extraction and validation calls locate these regions
from the image; no additional model call is required. Invalid or uncertain boxes
become `null`.

The PDF workspace uses these coordinates for clickable highlights and links
back from result records to the original page. Older results without coordinates
remain readable but have no region highlights. Deploy the updated Worker along
with the web changes so new extractions can return coordinates.

## Private document library

The production bindings are `DB` (`chemeagle-db`) and `DOCUMENTS`
(`chemeagle-documents`). Apply `migrations/0001_documents.sql` before deploying:

```bash
uv run pywrangler d1 migrations apply chemeagle-db --remote
uv run pywrangler deploy --keep-vars
```

The web gateway uses the existing `CHEMEAGLE_WORKER_URL` and
`CHEMEAGLE_WORKER_ACCESS_TOKEN`; no Cloudflare API credentials belong in Vercel.
It issues an HTTP-only signed browser workspace cookie. All storage routes require
both the server secret and workspace ID; every document lookup checks ownership.
The library belongs to this browser and hostname. Clearing cookies loses access;
there is no account login or cross-device recovery in this implementation.

Use **Save source** before extraction, or **Save document / Save review** after
extraction and edits. Saving is explicit, not automatic. PDFs/images are private
R2 objects, uploaded in 2 MiB parts (20 MiB maximum file). D1 stores their manifests
and metadata. Reopening verifies SHA-256 hashes and reconstructs the original file.
URL inputs store the link, not a copy of the remote image. Reviews keep PDF text,
source evidence, structures, condition edits and reset originals in immutable R2
JSON snapshots (3 MiB maximum). D1 switches the current snapshot atomically with
an optimistic revision check; outdated tabs receive 409. Provider/API credentials
are stripped recursively and are never part of the upload payload.

Failed uploads can be retried in the same workspace without creating another
record. Incomplete uploads are hidden. Old snapshots and abandoned source parts
are retained; this version does not provide deletion or retention cleanup.

For an actual D1/R2 round-trip check against local development bindings:

```bash
WORKER_ACCESS_TOKEN=local-storage-test uv run pywrangler dev --port 8787
# In a second terminal (no model/provider calls):
WORKER_ACCESS_TOKEN=local-storage-test python scripts/check_storage.py http://localhost:8787
```

The check uses its own random workspace and leaves an identifiable verification
record. For cloud verification, run local development with `remote: true` on both
bindings in a temporary config; do not commit development secrets or that config.
The October 6 deployment applied and recorded `0001_documents.sql` through the
signed-in D1 SQL console because the CLI OAuth grant lacked D1 migration access.
