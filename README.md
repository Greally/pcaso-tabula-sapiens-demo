# Tabula Sapiens blood in a WebGL viewer for Pcaso

An interactive viewer for 85,233 blood cells from Tabula Sapiens, with two views of the same cells: the first 8 principal components as a scatterplot matrix with one large panel, and the published UMAP. Colour cells by broad class, annotated cell type, finer subtypes, Leiden clusters or donor; brush to select, hover for details, search by ID or label.

It is a working prototype of a faster painter for [Pcaso](https://github.com/ClaytonSmith/Pcaso), which draws hundreds of thousands of points in WebGL where the current SVG painter slows sharply and crashes around 100,000.

**Live page:** `https://<your-username>.github.io/<repository-name>/` (once GitHub Pages is on; see below).

## Using the viewer

- **Switch view:** *PCs 1–8* or *UMAP* at the top. The colouring and any selection carry over, matched by cell ID, so you can select a cluster in the UMAP and see where those cells sit in PC space. Direct links: `#pcs` and `#umap` at the end of the address.
- **Colour by:** links in the side panel. Click a legend entry to highlight that category; click again to show all.
- **Select:** drag on the large panel. Points outside the box turn grey in every panel.
- **Inspect:** hover over a point; click to pin it.
- **Navigate:** scroll to zoom, Shift-drag to pan, double-click to reset. Click any small panel to show it large.
- **Search:** a cell ID or a label such as `neutrophil` or `b cell` (untick *exact match* for partial matches).
- **Save snapshot:** a PNG of the current view.
- **Load your own CSV:** any file with an ID column, 2–8 numeric axis columns and label columns.

Only the 8 most frequent categories in a column get their own colour; the rest share grey "Other". This is a deliberate limit for colour-blind readers and is one of the open design questions for Pcaso.

## Data

| Column | Meaning |
| --- | --- |
| `cell_id` | Cell barcode / ID from the source file |
| `PC1`–`PC8` | First 8 principal components (`X_pca` in the source file) |
| `broad_cell_class` | Broad class, e.g. granulocyte, t cell (9 categories) |
| `cell_type` | Cell Ontology cell type |
| `free_annotation` | Authors' finer subtype labels |
| `scvi_leiden_donorassay_full` | Leiden clusters from the whole atlas (scVI, donor/assay corrected) |
| `scvi_leiden_res05_tissue` | Leiden clusters within this tissue (resolution 0.5) |
| `donor_id` | Donor |

The Leiden clusters were computed on the scVI embedding, not on these PCs, so clusters can overlap in PC space.

**Source and licence.** Tabula Sapiens Consortium, *The Tabula Sapiens: A multiple-organ, single-cell transcriptomic atlas of humans*, Science 376, eabl4896 (2022). Downloaded from the [CZ CELLxGENE Discover collection](https://cellxgene.cziscience.com/collections/e5f58829-1a66-40b5-a624-9046778e74f5) and redistributed here under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Change made: reduced to the columns above. Expression values are not included.

## Rebuilding the data files

The PC view reads `ts_blood.csv`; the UMAP view reads `ts_blood_umap.csv`. Each can sit in `data/` or at the top of the repository.

```sh
python3 -m pip install --user anndata
cd ~/Downloads   # wherever the CELLxGENE .h5ad is
python3 tools/h5ad_to_pcaso.py "$(ls *.h5ad | head -1)" data/ts_blood.csv --pcs 8 \
    --meta broad_cell_class cell_type free_annotation scvi_leiden_donorassay_full scvi_leiden_res05_tissue donor_id
```

For the UMAP view (the blood-only scVI UMAP, which pairs with the `scvi_leiden_res05_tissue` clusters):

```sh
python3 tools/h5ad_to_pcaso.py "$(ls *.h5ad | head -1)" data/ts_blood_umap.csv --pcs 2 \
    --embedding X_umap_tissue_scvi_donorassay \
    --meta scvi_leiden_res05_tissue broad_cell_class cell_type free_annotation donor_id
```

Adjust the paths to where `tools/h5ad_to_pcaso.py` and the repository live. The first metadata column listed is the one shown on load.

## Publishing with GitHub Pages

1. Create a new **public** repository on GitHub (for example `pcaso-tabula-sapiens-demo`).
2. Upload everything in this folder, including `data/ts_blood.csv` (*Add file → Upload files*, drag the files and folders in, *Commit changes*). The website accepts files up to 25 MB; for a larger CSV, compress it (`gzip -k data/ts_blood.csv`), upload `ts_blood.csv.gz`, and set `dataUrl: 'data/ts_blood.csv.gz'` in `index.html`.
3. *Settings → Pages → Build and deployment*: Source **Deploy from a branch**, branch **main**, folder **/ (root)**, *Save*.
4. After a minute or two the page is live at the address shown on that settings page.

GitHub Pages sites are public: anyone with the link can open the page and download the data file.

## Developer mode

Add `#dev` to the address to switch to synthetic data (10,000 to 1,000,000 rows) and show the benchmark panel.
