#!/usr/bin/env python3
"""Convert a single-cell AnnData file (.h5ad) into a Pcaso datascape CSV:
cell ID, the first N principal components, then metadata columns.

    python3 h5ad_to_pcaso.py tabula_sapiens.h5ad ts_pcaso.csv \
        --pcs 8 --meta cell_type tissue_general donor_id --max-cells 300000

Only cell metadata (.obs) and embeddings (.obsm) are read; the expression
matrix stays on disk, so multi-gigabyte atlases convert on an ordinary laptop.
If the file has no X_pca, pass --compute-pca (needs scanpy and loads .X).

In Pcaso's settings page, mark cell_id as ID, PC1..PCn as Axis and the
metadata columns as Metadata.
"""
import argparse
import sys

import anndata as ad
import numpy as np
import pandas as pd


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('h5ad')
    ap.add_argument('out_csv')
    ap.add_argument('--pcs', type=int, default=8, help='number of PCs to export (Pcaso takes 2-8)')
    ap.add_argument('--embedding', default='X_pca', help='obsm key holding the PCs')
    ap.add_argument('--meta', nargs='*', default=None,
                    help='obs columns to export; default: common cluster/cell-type columns that exist')
    ap.add_argument('--max-cells', type=int, default=0, help='random subsample to this many cells (0 = all)')
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--compute-pca', action='store_true', help='run scanpy PCA if the embedding is missing')
    a = ap.parse_args()

    if not 2 <= a.pcs <= 8:
        sys.exit('--pcs must be between 2 and 8 (Pcaso limit)')

    adata = ad.read_h5ad(a.h5ad, backed='r')
    print(f'{adata.n_obs:,} cells; obsm keys: {list(adata.obsm.keys())}')

    if a.embedding in adata.obsm:
        pcs = np.asarray(adata.obsm[a.embedding][:, :a.pcs], dtype=np.float32)
    elif a.compute_pca:
        import scanpy as sc  # only needed for this path
        adata = adata.to_memory()
        sc.pp.normalize_total(adata)
        sc.pp.log1p(adata)
        sc.pp.highly_variable_genes(adata, n_top_genes=2000)
        sc.pp.pca(adata, n_comps=max(a.pcs, 10), mask_var='highly_variable')
        pcs = adata.obsm['X_pca'][:, :a.pcs].astype(np.float32)
    else:
        sys.exit(f'No {a.embedding} in this file. Choose another with --embedding, or add --compute-pca.')

    if pcs.shape[1] < a.pcs:
        sys.exit(f'{a.embedding} has only {pcs.shape[1]} components')

    default_meta = ['cell_type', 'leiden', 'louvain', 'cluster', 'clusters', 'seurat_clusters',
                    'tissue', 'tissue_general', 'donor_id', 'sex', 'batch', 'assay']
    meta = a.meta if a.meta is not None else [c for c in default_meta if c in adata.obs.columns]
    missing = [c for c in meta if c not in adata.obs.columns]
    if missing:
        sys.exit(f'obs has no column(s) {missing}; available: {list(adata.obs.columns)}')

    df = pd.DataFrame(pcs, columns=[f'PC{i + 1}' for i in range(a.pcs)])
    df.insert(0, 'cell_id', adata.obs_names.astype(str))
    for c in meta:
        df[c] = adata.obs[c].astype(str).replace({'nan': ''}).to_numpy()

    if a.max_cells and len(df) > a.max_cells:
        df = df.sample(n=a.max_cells, random_state=a.seed).reset_index(drop=True)

    df.to_csv(a.out_csv, index=False, float_format='%.5f')
    print(f'wrote {len(df):,} cells x {a.pcs} PCs + {meta} to {a.out_csv}')
    for c in meta:
        print(f'  {c}: {df[c].nunique():,} distinct values')


if __name__ == '__main__':
    main()
