# Brand Maker — Happy Path Walkthrough

This document provides a clear, step-by-step guide to using **Brand Maker** from start to finish. Follow these exact steps to create a brand workspace, leverage AI to auto-fill missing sections, edit your brand system, and export a complete Brand Bible.

---

## Quick Map of the Web Application

```
http://127.0.0.1:8000/
 ├── /                         --> Home Page (Create Workspace & View Workspaces)
 ├── /brand-systems/<brand_id> --> Brand Workshop (Brief, AI Generation, Section Editor, Assets)
 └── /brand-systems/<brand_id>/bible --> Brand Bible (current draft view, Font picker, Export)
```

---

## Step 1: Start the Local Application

1. Open your terminal in the `brand-maker-spec` repository root.
2. Run the application server:
   ```bash
   uv run brand-maker
   ```
3. Open your browser and navigate to:
   ```
   http://127.0.0.1:8000
   ```

---

## Step 2: Create a Brand Workspace

On the main page (`http://127.0.0.1:8000/`):

1. **What are you starting with?**: Choose your entry path (*Raw idea*, *Named concept*, or *Existing project*).
2. **How should AI help?**: Select your preferred AI mode (*Advisor*, *Copilot*, or *Autonomous strategist*).
3. **Brand or working name**: Enter your brand's name (e.g., `Northstar Books`).
4. **What do you already know?**: *(Optional)* Add a short description, target audience, or brand core context.
5. **Your name**: Enter your owner name.
6. Click **`Create workspace`**. You will automatically be redirected to your **Brand Workshop** page.

---

## Step 3: Fill Out (or Auto-Suggest) the Founding Brief

At the top of the **Brand Workshop** page (`/brand-systems/<brand_id>`):

1. Locate the **Founding brief** section.
2. You can use the quick **Suggested brief answers** buttons to auto-populate starting text:
   - Click **`Use a starter objective`**
   - Click **`Use a starter audience`**
   - Click **`Use a starter success measure`**
3. Fill in any other fields you know (Objective, Audience, Category, Competitors, etc.).
4. *Tip:* Leave anything unknown blank. Every field auto-saves when you pause typing. If an autosave encounters a validation or revision conflict (409/422), it stops retrying automatically and offers an explicit Retry save button.

---

## Step 4: Auto-Fill Blank Sections with AI Generation

Scroll down past the brief to find the **Generate a starting point** card.

### Option A: Fill or Refresh Every Unlocked Section
* Click the **`Generate or refresh complete draft`** button.
* The AI generation engine will process each section in dependency order (Core Identity → Strategy → Colors → Typography → Voice & Tone → etc.), using your founding brief and any existing filled sections as ground truth context.
* You can watch the progress log in real time below the buttons via SSE streaming.
* **In-flight controls:** You can **Pause**, **Resume**, or **Cancel** generation at any time. If you reload the page, the workshop automatically reattaches to the active or paused run.


### Option B: Fill One Selected Blank Section
1. Scroll down to the **Section Editor** at the bottom of the page.
2. In the left navigation sidebar under *Brand sections*, click the section you want to complete (e.g. `Voice and Tone`).
3. Scroll back up to *Generate a starting point* and click **`Generate selected section`**.
4. The AI synthesizes that section **and any unlocked sections it depends on** — a section is only as good as the strategy under it. Lock or approve the prerequisites you want left alone.

### Option C: Re-align an Existing Brand to the Brief
* Edit the founding brief, wait for its save confirmation, then click
  **`Generate or refresh complete draft`**.
* Every **unlocked** section is regenerated from the current brief. Locked sections
  are preserved.
* This replaces unlocked section content, so lock or approve anything you want to
  keep first.

---

## Step 5: Review, Edit, and Lock Your Brand System

Scroll down to the **Section Editor**:

1. Use the left sidebar menu to navigate between brand sections.
2. Expand content groups (**Prose**, **Rules**, **Tokens**, **Examples**, **Patterns**) to add, reorder, or edit fields manually.
3. Update the **Section status** (`incomplete` → `draft` → `reviewed` → `approved`).
4. *Note on Locking:* Lock a section (or set its status to `approved`) to make it an anchor point. When you run AI generation again later, locked and approved sections are preserved and fed into the AI as established context. Editing a section by hand does **not** protect it on its own — only the lock and the approved status do. If you lock or edit a section while generation is already running, your version wins and the generated one is dropped.

---

## Step 6: Generate Logos and Production Assets

Locate the **Logos and production assets** card:

1. **AI Logo Generation**: Enter any specific instructions into the *Extra instructions* field (e.g., `Minimalist line mark, monochrome, legibility at small scale`) and click **`Generate logo`**.
2. **Asset Derivatives**: Select an uploaded or generated raster logo from the *Source raster logo* dropdown, then click:
   - **`Create favicon + app icons`**
   - **`Create selected AI variants`**
   - **`Vectorize to SVG`**

---

## Step 7: View and Export the Brand Bible

1. In the header of the Workshop page, click **`View complete brand bible`** (or go to `/brand-systems/<brand_id>/bible`).
2. **In-place Prose Editing**: Click **`Edit in place`** to make live inline edits directly on prose blocks.
3. **Typography Customization**: Use the font pickers to select Google Fonts for headings and body text in real time.
4. **Theme Preview**: Toggle between light and dark mode preview using **`Preview dark mode`**.
5. **Export / Print**: Click **`Print or save PDF`** for the browser print dialog, or
   use **`Export`** to download a PDF, Markdown, CSS/JSON/Tailwind tokens, or the
   brand-kit ZIP.

---

## Step 8: Revisions, Backups, and Brand Governance

Scroll to the **Governance and revisions** card at the bottom of the Workshop page:

1. **Undo / Redo**: Step backward or forward through canonical revisions.
2. **Download Backup**: Export a self-contained, checksum-verified ZIP archive of the current workspace and its assets.
3. **Restore Backup**: Restore a prior backup. The system validates that the backup file belongs to the current brand (`expectedBrandId`) to prevent accidental cross-brand overwrite.
4. **Review, Approval, and Immutable Local Version**:
   - Open the **Review, approval, and immutable local version** collapsible panel.
   - **Step 1: Record your approval**: Enter an owner review note into *Your review note*, verify the saved revision number, check the explicit confirmation (*"I reviewed saved revision N and approve it."*), and click **`Record my approval`**. The status is announced politely beside the action. Any unsaved edits, revision advances, or pending section/brief saves immediately clear unconsumed approval checkboxes.
   - **Step 2: Save an immutable local version**: Requires approval on that same saved revision. Enter a valid semantic version (e.g., `1.0.0`, must be 3 dot-separated integers) and a change summary, check the confirmation (*"Save an immutable local version of saved revision N; no external publication."*), and click **`Save local version`**. Upon success, verified direct download links appear for both Markdown (`/exports/markdown`) and archive bundle (`/exports/archive`). Nothing is deployed or sent externally.
   - **Reset Confirmations**: Click **`Clear review confirmations`** at any time to uncheck review confirmation boxes without submitting.
5. **Move to Trash & Restore**: Discarded brands move to a recoverable trash. From the home page (`/brand-systems`), open the **Recoverable trash** panel to inspect or restore them.

---

## Step 9: Guided Workshop CLI & Offline Mode

- **Zero-Key Manual Operation**: All workspace creation, manual editing, revisions, backups, and restores work completely offline without an `OPENROUTER_API_KEY`.
- **Guided Workshop (`mkbrand`)**: Run `uv run mkbrand` to conduct a 9-phase terminal interview.
- **Offline Handoff Import**: Run `uv run mkbrand handoff --database /path/to/brands.db --owner "Your Name"` (or `uv run brand-workshop-import ...`) to import workshop captures idempotently into living workspaces.

---

## Summary Checklist

- [x] Run `uv run brand-maker` and open `http://127.0.0.1:8000`
- [x] Create workspace (manual or AI-assisted)
- [x] Use starter buttons in Founding Brief
- [x] Click **`Generate or refresh complete draft`** to fill or refresh unlocked sections
- [x] Review & edit sections in the Section Editor
- [x] Generate logo & asset variants
- [x] View and print your complete Brand Bible
- [x] Manage revisions, backups, approvals, and releases in the Governance panel
- [x] Optional: Conduct a terminal session with `mkbrand` and import via `mkbrand handoff`
