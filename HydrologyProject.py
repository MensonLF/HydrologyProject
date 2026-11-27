import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")

with app.setup:
    import marimo as mo
    import copy
    import rasterio
    from pysheds.grid import Grid
    import dtm_plot_templates
    import os
    import numpy as np
    import pandas as pd


@app.cell(disabled=True, hide_code=True)
def _():
    import sys
    from pathlib import Path
    from rasterio.merge import merge
    from rasterio.transform import from_bounds
    from rasterio.warp import reproject, Resampling
    from rasterio.windows import transform as window_transform

    DTM_dir = Path('../data/DTM/IN')
    # Cartella con i TIFF
    tif_files = [str(p) for p in DTM_dir.glob('*.tif')]
    srcs = [rasterio.open(fp) for fp in tif_files]
    mosaic, out_transform = merge(srcs)
    # Apri i dataset
    base_meta = srcs[0].meta.copy()
    src_crs = base_meta['crs']
    # Unisci i dataset
    new_res = 100  # mosaic shape: (bands, rows, cols)
    left = out_transform.c
    # Prendi un profilo base (dal primo raster) e aggiornalo
    top = out_transform.f
    right = left + out_transform.a * mosaic.shape[2]
    bottom = top + out_transform.e * mosaic.shape[1]
    # Risoluzione desiderata (in metri)
    new_width = int(round((right - left) / new_res))
    new_height = int(round((top - bottom) / new_res))
    # Calcola i bounds del mosaico dalla dimensione e dal transform
    # left, top = out_transform * (0, 0)
    # right, bottom = out_transform * (mosaic.shape[2], mosaic.shape[1])
    # In alternativa, usa gli elementi del transform:
    new_transform = from_bounds(left, bottom, right, top, new_width, new_height)
    dst_dtype = 'float32'
    _dst = np.empty((mosaic.shape[0], new_height, new_width), dtype=np.float32)
    nodata = base_meta.get('nodata', None)  # out_transform.e è negativo
    if nodata is None:
    # Nota: out_transform.a > 0 (pixel width), out_transform.e < 0 (pixel height)
    # Calcolo robusto usando estensione e nuova risoluzione
        pass
    for b in range(mosaic.shape[0]):
        reproject(source=mosaic[b], destination=_dst[b], src_transform=out_transform, src_crs=src_crs, dst_transform=new_transform, dst_crs=src_crs, resampling=Resampling.average, src_nodata=nodata, dst_nodata=nodata)
    # Nuovo transform coerente con bounds e risoluzione
    _out_meta = base_meta.copy()
    _out_meta.update({'driver': 'GTiff', 'height': new_height, 'width': new_width, 'transform': new_transform, 'count': mosaic.shape[0], 'dtype': dst_dtype, 'nodata': nodata})
    # Prepara array di destinazione
    out_path = '../data/DTM/OUT/DTM_merged.tif'
    with rasterio.open(out_path, 'w', **_out_meta) as dest:
        dest.write(mosaic)
    # Gestione nodata (se presente nei sorgenti, adotta un valore comune)
    for src in srcs:
    # Esegui il resampling/aggregazione
    # Aggiorna metadati
    # Scrivi il file risultante
    # Chiudi i dataset sorgente
        src.close()  # Se non definito, si può omettere o impostare esplicitamente un valore  # nodata = -9999  # GTiff --> GeoTIFF .tif; AAIGrid --> ASCII Grid .asc
    return


@app.function(hide_code=True)
def sottobacini(grid, branches, fdir, dirmap):
    """
    grid: istanza di pysheds.grid.Grid già inizializzata
    branches: GeoJSON FeatureCollection (risultato di grid.extract_river_network)
    fdir, dirmap: dati di direzione/ mapping usati per catchment
    restituisce: lista di pysheds.sview.Raster, uno per catchment determinato
    """
    def last_coord(feature):
        geom = feature.get('geometry', {})
        gtype = geom.get('type')
        coords = geom.get('coordinates', [])
        if gtype == 'LineString' and isinstance(coords, list) and coords:
            # coords è una lista di [x, y], prendiamo la penultima
            return coords[-2]
        elif gtype == 'MultiLineString' and isinstance(coords, list) and coords:
            # coords[last] è una LineString; prendiamo la penultima coordinata del last LineString
            last_linestring = coords[-2]
            if isinstance(last_linestring, list) and last_linestring:
                return last_linestring[-2]
        # caso non gestito
        return None

    features = branches.get('features', [])
    risultati = []

    # iteriamo dal penultimo all'inizio (indice len(features)-2 .. 0)
    for idx in range(len(features) - 2, -1, -1):
        coord = last_coord(features[idx])
        if coord is None:
            # salto se non è possibile determinare una coordinata di chiusura
            continue

        x_snap, y_snap = coord[0], coord[1]

        # lavoro su una copia del grid per non alterare lo stato originale
        grid_copy = copy.deepcopy(grid)

        # calcolo del catching/ bacino a questa chiusura
        catch = grid_copy.catchment(x=x_snap, y=y_snap, fdir=fdir, dirmap=dirmap, xytype='coordinate')
        grid_copy.clip_to(catch)
        clipped_catch = grid_copy.view(catch)

        # salvo il raster risultante
        risultati.append(clipped_catch)

    return risultati


@app.function(hide_code=True)
def get_array_from_r(r):
    """Estrai un array 2D da un oggetto raster-like o da un numpy array."""
    if isinstance(r, np.ndarray):
        arr = r
    else:
        for attr in ('values', 'data', 'array', 'view', 'raster'):
            if hasattr(r, attr):
                arr = getattr(r, attr)
                break
        else:
            arr = np.asarray(r)
    arr = np.asarray(arr)
    if arr.ndim == 3 and arr.shape[0] == 1:
        arr = arr[0]
    if arr.ndim != 2:
        raise ValueError("L'array del raster deve essere 2D")
    return arr


@app.function(hide_code=True)
def get_transform_crs(raster_obj, grid=None, transform=None, crs=None):
    tr = transform
    if tr is None:
        for attr in ('affine', 'transform'):
            if hasattr(raster_obj, attr):
                tr = getattr(raster_obj, attr)
                break
    if tr is None and grid is not None and hasattr(grid, 'affine'):
        tr = getattr(grid, 'affine')

    c = crs
    if c is None:
        if hasattr(raster_obj, 'crs'):
            c = getattr(raster_obj, 'crs')
        elif grid is not None and hasattr(grid, 'crs'):
            c = getattr(grid, 'crs')

    return tr, c


@app.function(hide_code=True)
def save_rasters_to_geotiff(rasters, out_dir, prefix='catch', grid=None,
                            transform=None, crs=None, nodata=-9999, dtype=None):
    """
    Salva una lista di oggetti (pysheds.sview.Raster o numpy arrays) in GeoTIFF.
    Gestisce booleani e controlla compatibilità tra dtype e nodata.
    """
    os.makedirs(out_dir, exist_ok=True)
    saved_files = []

    for i, r in enumerate(rasters):
        arr = get_array_from_r(r)

        # converti boolean a float32 (permette valori nodata come -9999)
        if np.issubdtype(arr.dtype, np.bool_):
            arr = arr.astype('float32')

        # scelta dtype di output iniziale
        out_dt = np.dtype(dtype) if dtype is not None else arr.dtype
        out_dt = np.dtype(out_dt)  # normalizza

        # se nodata è NaN => forza dtype float
        nodata_is_nan = isinstance(nodata, float) and np.isnan(nodata)

        # se out_dt è intero, controlla se nodata è rappresentabile
        if np.issubdtype(out_dt, np.integer):
            if nodata_is_nan:
                # nodata NaN non rappresentabile su interi -> forza float32
                out_dt = np.dtype('float32')
            else:
                # se nodata non è un intero esatto, forziamo float
                try:
                    nodata_int = int(nodata)
                    if float(nodata_int) != float(nodata):
                        out_dt = np.dtype('float32')
                except Exception:
                    out_dt = np.dtype('float32')

                # se nodata intero esiste, controlla range
                if np.issubdtype(out_dt, np.integer):
                    try:
                        iinfo = np.iinfo(out_dt)
                        if nodata_int < iinfo.min or nodata_int > iinfo.max:
                            out_dt = np.dtype('float32')
                    except Exception:
                        out_dt = np.dtype('float32')

        elif np.issubdtype(out_dt, np.floating):
            # float ok per NaN o nodata numerici
            pass
        else:
            # altri tipi (es. complex) -> fallback a float32
            out_dt = np.dtype('float32')

        # prepara array da scrivere, rispettando out_dt e impostando nodata dove serve
        if np.issubdtype(out_dt, np.floating):
            arr_to_write = arr.astype(out_dt, copy=True)
            # sostituisci NaN con valore nodata (se nodata non è NaN)
            if not nodata_is_nan and np.issubdtype(arr_to_write.dtype, np.floating):
                nan_mask = np.isnan(arr_to_write)
                if np.any(nan_mask):
                    arr_to_write[nan_mask] = nodata
        else:
            # out_dt è intero
            arr_to_write = arr.copy()
            # se arr era float, serve gestire NaN prima del cast
            if np.issubdtype(arr.dtype, np.floating):
                nan_mask = np.isnan(arr)
                if np.any(nan_mask):
                    # nodata dovrebbe essere rappresentabile come intero a questo punto
                    try:
                        nodata_int = int(nodata)
                    except Exception:
                        # impossibile: fallback a float32
                        out_dt = np.dtype('float32')
                        arr_to_write = arr.astype(out_dt, copy=True)
                        if not nodata_is_nan:
                            arr_to_write[np.isnan(arr_to_write)] = nodata
                    else:
                        arr_to_write = np.where(nan_mask, nodata_int, arr_to_write)
            # ora cast a intero definitivo
            if np.issubdtype(out_dt, np.integer):
                arr_to_write = arr_to_write.astype(out_dt, copy=False)

        # definisci il valore nodata scritto nel file coerente con out_dt
        if np.issubdtype(out_dt, np.integer):
            nodata_to_write = int(nodata) if not nodata_is_nan else None
        else:
            # float dtype
            nodata_to_write = float(nodata) if not nodata_is_nan else np.nan

        # recupera transform e crs
        tr, c = get_transform_crs(r, grid=grid, transform=transform, crs=crs)
        if tr is None:
            raise ValueError("Serve un Affine transform per il GeoTIFF (passa transform o assicurati che grid.affine esista)")

        out_path = os.path.join(out_dir, f"{prefix}_{i:03d}.tif")

        # scrive con rasterio
        with rasterio.open(
            out_path, 'w',
            driver='GTiff',
            height=arr_to_write.shape[0],
            width=arr_to_write.shape[1],
            count=1,
            dtype=arr_to_write.dtype,
            crs=c,
            transform=tr,
            nodata=nodata_to_write,
            compress='lzw'
        ) as dst:
            dst.write(arr_to_write, 1)

        saved_files.append(out_path)

    return saved_files


@app.function(hide_code=True)
def choose_dtype_for_maxid(max_id, forced_dtype=None):
    """Scegli dtype numpy/rasterio sensato in base al valore massimo ID richiesto."""
    if forced_dtype is not None:
        return np.dtype(forced_dtype)
    if max_id <= np.iinfo(np.uint8).max:
        return np.dtype('uint8')
    if max_id <= np.iinfo(np.uint16).max:
        return np.dtype('uint16')
    # altrimenti usare int32
    return np.dtype('int32')


@app.function(hide_code=True)
def stack_catchments_to_id_raster(rasters, out_path, grid=None,
                                  transform=None, crs=None,
                                  nodata=0, start_id=1, overlap='last',
                                  dtype=None, compress='lzw'):
    """
    Combina una lista di raster (pysheds.sview.Raster o numpy arrays) in un unico GeoTIFF
    dove ogni pixel ha l'ID del sottobacino (start_id + indice).
    Parametri principali:
    - rasters: lista di raster-like
    - out_path: percorso file .tif di output
    - grid: opzionale oggetto grid per trasform e crs se mancanti
    - nodata: valore di background (default 0). Deve essere rappresentabile dal dtype scelto.
    - start_id: id del primo raster (default 1)
    - overlap: 'last' (default) -> l'ultimo raster nella lista sovrascrive, 'first' -> primo occupante mantiene il valore
    - dtype: forzare dtype (es. 'uint16'); se None viene scelto automaticamente
    - compress: compressione per GeoTIFF
    Ritorna: percorso del file scritto.
    """
    if overlap not in ('last', 'first'):
        raise ValueError("overlap deve essere 'last' o 'first'")

    if not rasters:
        raise ValueError("La lista di rasters è vuota")

    # Ottieni shape dal primo raster e transform/crs
    first = rasters[0]
    first_arr = get_array_from_r(first)
    out_shape = first_arr.shape  # (rows, cols)

    tr, c = get_transform_crs(first, grid=grid, transform=transform, crs=crs)
    if tr is None:
        raise ValueError("Serve un Affine transform (passalo o assicurati che grid.affine esista)")

    # determina dtype in base al numero di rasters e eventuale dtype forzato
    n = len(rasters)
    max_id = start_id + n - 1
    out_dt = choose_dtype_for_maxid(max_id, forced_dtype=dtype)

    # assicurati che nodata sia rappresentabile; altrimenti scegli altro dtype
    if np.issubdtype(out_dt, np.unsignedinteger) and nodata < 0:
        # non possibile usare nodata negativo su uint -> forza int32
        out_dt = np.dtype('int32')

    # crea array di output inizializzato a nodata
    out_arr = np.full(out_shape, fill_value=nodata, dtype=out_dt)

    # itera e imposta ID dove la maschera del catch è valida
    for i, r in enumerate(rasters):
        arr = get_array_from_r(r)
        if arr.shape != out_shape:
            raise ValueError(f"Shape mismatch al raster index {i}: {arr.shape} != {out_shape}")

        # definisci maschera: booleani, o pixel finiti e non-zero
        if np.issubdtype(arr.dtype, np.bool_):
            mask = arr.astype(bool)
        else:
            mask = np.isfinite(arr) & (arr != 0)

        if not np.any(mask):
            continue

        id_val = start_id + i

        if overlap == 'last':
            out_arr[mask] = id_val
        else:  # 'first'
            free_mask = (out_arr == nodata)
            assign_mask = mask & free_mask
            out_arr[assign_mask] = id_val

    # scrivi con rasterio
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with rasterio.open(
        out_path, 'w',
        driver='GTiff',
        height=out_shape[0],
        width=out_shape[1],
        count=1,
        dtype=out_arr.dtype,
        crs=c,
        transform=tr,
        nodata=nodata,
        compress=compress
    ) as dst:
        dst.write(out_arr, 1)

    return out_path


@app.cell
def _():
    # Read elevation raster
    # ----------------------------
    grid = Grid.from_raster("data/DTM/OUT/DTM_merged.tif")
    dem = grid.read_raster("data/DTM/OUT/DTM_merged.tif")
    return dem, grid


@app.cell
def _(dem, grid):
    dtm_plot_templates.digital_elevation_map(dem=dem, grid=grid)
    return


@app.cell
def _(dem, grid):
    # Condition DEM
    # ----------------------
    # Fill pits in DEM
    pit_filled_dem = grid.fill_pits(dem)

    # Fill depressions in DEM
    flooded_dem = grid.fill_depressions(pit_filled_dem)

    # Resolve flats in DEM
    inflated_dem = grid.resolve_flats(flooded_dem)
    return (inflated_dem,)


@app.cell
def _(grid, inflated_dem):
    # Determine D8 flow directions from DEM
    # ----------------------
    # Specify directional mapping
    dirmap = (64, 128, 1, 2, 4, 8, 16, 32)

    # Compute flow directions
    # -------------------------------------
    fdir = grid.flowdir(inflated_dem)
    return dirmap, fdir


@app.cell
def _(dirmap, fdir, grid):
    dtm_plot_templates.flow_direction_grid(grid=grid, dirmap=dirmap, fdir=fdir)
    return


@app.cell
def _(dirmap, fdir, grid):
    acc = grid.accumulation(fdir, dirmap=dirmap)
    return (acc,)


@app.cell(disabled=True, hide_code=True)
def _(acc, grid):
    acc_path = 'data/DTM/OUT/DTM_acc.tif'
    from rasterio.transform import Affine
    transform = grid.affine
    crs = grid.crs
    _out_meta = {'driver': 'GTiff', 'height': acc.shape[0], 'width': acc.shape[1], 'count': 1, 'dtype': acc.dtype.name, 'crs': crs, 'transform': transform, 'nodata': None}
    with rasterio.open(acc_path, 'w', **_out_meta) as _dst:
        _dst.write(acc, 1)
    return


@app.cell
def _(acc, grid):
    dtm_plot_templates.flow_accumulation(grid=grid, acc=acc)
    return


@app.cell
def _(acc, dirmap, fdir, grid):
    # Delineate a catchment
    # ---------------------
    # Specify pour point
    x, y = 638162.4, 5101197.4

    # Snap pour point to high accumulation cell
    x_snap, y_snap = grid.snap_to_mask(acc > 50000, (x, y))

    # Delineate the catchment
    catch = grid.catchment(x=x_snap, y=y_snap, fdir=fdir, dirmap=dirmap, xytype='coordinate')

    # Crop and plot the catchment
    # ---------------------------
    # Clip the bounding box to the catchment
    grid.clip_to(catch)
    clipped_catch = grid.view(catch)
    return clipped_catch, x_snap, y_snap


@app.cell
def _(clipped_catch, grid):
    dtm_plot_templates.delineated_catchment(grid=grid, clipped_catch=clipped_catch)
    return


@app.cell
def _(clipped_catch, dem, grid):
    mask = get_array_from_r(clipped_catch)
    dem_arr = get_array_from_r(grid.view(dem))
    dem_clipped = np.where(mask, dem_arr, np.nan)
    dtm_plot_templates.digital_elevation_map(grid=grid, dem=dem_clipped)
    return (mask,)


@app.cell
def _(acc, dirmap, fdir, grid):
    # Extract river network
    # ---------------------
    branches = grid.extract_river_network(fdir, acc > 100, dirmap=dirmap)
    return (branches,)


@app.cell
def _(branches, grid):
    dtm_plot_templates.d8_channels(grid=grid, branches=branches)
    return


@app.cell
def _(branches, clipped_catch, dirmap, fdir, grid):
    results = sottobacini(branches=branches,dirmap=dirmap,fdir=fdir,grid=grid)
    results.insert(0, clipped_catch)
    results.reverse()
    return (results,)


@app.cell
def _(grid, results):
    dtm_plot_templates.delineated_catchment(grid=grid, clipped_catch=results[253])
    return


@app.cell(disabled=True, hide_code=True)
def _(grid, results):
    out_files = save_rasters_to_geotiff(
        results,
        out_dir=r'data\DTM\OUT\sottobacini',
        prefix='catch',
        grid=grid,
        nodata=-9999
    )
    print("Salvati:", out_files)
    return


@app.cell
def _(branches, grid, results):
    watersheds = {}

    branches_features = branches.get('features', [])
    start_points = []
    end_points = []
    for branch in branches_features:
        geom = branch.get('geometry', {})
        coords = geom.get('coordinates', [])
        start_points.append(coords[0])
        end_points.append(coords[-1])

    source_branches = [i for i, x in enumerate(start_points) if x not in end_points]
    #print("Sottobacini OK: ", source_branches)

    for i in source_branches:
        watersheds[i] = results[i]

    check_list = list(range(len(branches_features)))
    not_source_branches = [x for x in check_list if x not in source_branches]
    #print(not_source_branches)
    for i in range(len(not_source_branches)):
        not_source_idx = not_source_branches[i]
        not_source = grid.view(results[not_source_idx])
        #print(not_source_idx)

        start_pt = branches_features[not_source_idx].get('geometry', {}).get('coordinates', [])[0]

        other_points_idx = [i for i, x in enumerate(end_points) if x == start_pt]
        #print(other_points_idx)
        other_points = [grid.view(results[i]) for i in other_points_idx]
        for op in other_points:
            not_source = not_source & ~op
        watersheds[not_source_idx] = not_source
    return branches_features, check_list, start_points, watersheds


@app.cell
def _(branches_features, check_list, start_points):
    downstream_branches = []
    branches_coordinates = []
    branches_lenght = []

    for tributary in check_list:
        branches_coordinates = branches_features[tributary].get('geometry', {}).get('coordinates', [])
        end_pt = branches_coordinates[-1]
        downstream_branches.append(next((i for i, x in enumerate(start_points) if x == end_pt), None))

        pts = np.asarray(branches_coordinates)
        diffs = pts[1:] - pts[:-1] # seq[start:stop:step]
        branches_lenght.append(round(np.hypot(diffs[:,0], diffs[:,1]).sum(), 2)) # array NumPy 2D [riga,colonna] 

    df = pd.DataFrame({
        'Id': check_list,
        'Downstream Branch': downstream_branches,
        'Length': branches_lenght
    })
    return (df,)


@app.cell
def _(grid, watersheds):
    watersheds_list = [grid.view(watersheds[k]) for k in sorted(watersheds.keys())]
    return (watersheds_list,)


@app.cell
def _(grid, watersheds_list):
    import matplotlib.pyplot as plt

    # Costruisci un raster ID: ogni pixel = numero del sottobacino (0 = sfondo)
    n = len(watersheds_list)
    id_raster = np.full(get_array_from_r(watersheds_list[0]).shape, np.nan, dtype=np.float32)
    for i2, r2 in enumerate(watersheds_list):
        arr2 = get_array_from_r(r2)
        mask2 = arr2.astype(bool) if np.issubdtype(arr2.dtype, np.bool_) else np.isfinite(arr2) & (arr2 != 0)
        id_raster[mask2] = i2 + 1

    fig, ax = plt.subplots(figsize=(8, 6))
    fig.patch.set_alpha(0)
    cmap = plt.get_cmap('nipy_spectral', max(n, 2))  # n colori distinti
    im = ax.imshow(id_raster, extent=grid.extent, cmap=cmap, interpolation='nearest', zorder=1)
    plt.colorbar(im, ax=ax, label='ID sottobacino', shrink=0.5)
    plt.grid(zorder=0)
    plt.title(f'Tutti i sottobacini (n={n})', size=14)
    plt.xlabel('Longitude')
    plt.ylabel('Latitude')
    plt.tight_layout()
    fig
    return


@app.cell(disabled=True, hide_code=True)
def _(grid, watersheds_list):
    out = stack_catchments_to_id_raster(
        watersheds_list,
        out_path=r"data/DTM/OUT/sottobacini/Watersheds.tif",
        grid=grid,         # se grid contiene affine/crs
        nodata=-999,          # 0 sarà il valore di background (nessun sottobacino)
        start_id=0,        # il primo raster avrà id=1, il successivo id=2, ...
        overlap='last'     # in caso di sovrapposizione l'ultimo nella lista sovrascrive
    )
    print("Salvato:", out)
    return


@app.cell
def _(dirmap, fdir, grid, mask):
    fdir_arr = get_array_from_r(grid.view(fdir))
    fdir_clipped = np.where(mask, fdir_arr, np.nan)
    dtm_plot_templates.flow_direction_grid(grid=grid, dirmap=dirmap, fdir=fdir_clipped)
    return


@app.cell
def _(df, watersheds_list):
    areas = []
    x_centroids = []
    y_centroids = []

    for r in watersheds_list:
        arr = np.asarray(r)
        T = getattr(r, 'affine')
        xres = T.a
        yres = -T.e
        xmin = T.c
        ymax = T.f

        # area
        n_true = arr.sum()
        cell_area = xres * yres
        areas.append(cell_area * n_true)

        # centroide
        rows, cols = np.nonzero(arr)
        xs = xmin + (cols + 0.5) * xres
        ys = ymax - (rows + 0.5) * yres

        x_centroids.append(round((xs.mean() if len(xs) else None), 2))
        y_centroids.append(round((ys.mean() if len(ys) else None), 2))

    df['Area'] = areas
    df['x Centroide'] = x_centroids
    df['y Centroide'] = y_centroids
    mo.ui.table(df, page_size=50, selection=None)
    return


@app.cell
def _(dirmap, fdir, grid, x_snap, y_snap):
    # Calculate distance to outlet from each cell
    # -------------------------------------------
    dist = grid.distance_to_outlet(x=x_snap, y=y_snap, fdir=fdir, dirmap=dirmap,
                                   xytype='coordinate')
    return (dist,)


@app.cell
def _(dist, grid):
    dtm_plot_templates.distance_to_outlet(grid=grid, dist=dist)
    return


@app.cell
def _(grid):
    print(type(grid))
    print(grid)
    return


if __name__ == "__main__":
    app.run()
