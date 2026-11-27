import marimo

__generated_with = "0.23.2"
app = marimo.App(width="medium")

with app.setup:
    import numpy as np
    import matplotlib.pyplot as plt
    from matplotlib import colors
    import seaborn as sns


@app.function
def digital_elevation_map(dem, grid):
    fig, ax = plt.subplots(figsize=(8,6))
    fig.patch.set_alpha(0)

    plt.imshow(dem, extent=grid.extent, cmap='terrain', zorder=1)
    plt.colorbar(label='Elevation (m)')
    plt.grid(zorder=0)
    plt.title('Digital elevation map', size=14)
    plt.xlabel('Longitude')
    plt.ylabel('Latitude')
    plt.tight_layout()
    return fig


@app.function
def flow_direction_grid(grid, fdir, dirmap):
    fig = plt.figure(figsize=(8, 6))
    fig.patch.set_alpha(0)

    plt.imshow(fdir, extent=grid.extent, cmap='viridis', zorder=2)
    boundaries = ([0] + sorted(list(dirmap)))
    plt.colorbar(boundaries=boundaries,
                 values=sorted(dirmap))
    plt.xlabel('Longitude')
    plt.ylabel('Latitude')
    plt.title('Flow direction grid', size=14)
    plt.grid(zorder=-1)
    plt.tight_layout()
    return fig


@app.function
def flow_accumulation(grid, acc):
    fig, ax = plt.subplots(figsize=(8, 6))
    fig.patch.set_alpha(0)
    plt.grid('on', zorder=0)
    im = ax.imshow(acc, extent=grid.extent, zorder=2,
                   cmap='cubehelix',
                   norm=colors.LogNorm(1, acc.max()),
                   interpolation='bilinear')
    plt.colorbar(im, ax=ax, label='Upstream Cells')
    plt.title('Flow Accumulation', size=14)
    plt.xlabel('Longitude')
    plt.ylabel('Latitude')
    plt.tight_layout()
    return fig


@app.function
def delineated_catchment(grid, clipped_catch):
    fig, ax = plt.subplots(figsize=(8,6))
    fig.patch.set_alpha(0)

    plt.grid('on', zorder=0)
    im = ax.imshow(np.where(clipped_catch, clipped_catch, np.nan), extent=grid.extent,
                   zorder=1, cmap='Greys_r')
    plt.xlabel('Longitude')
    plt.ylabel('Latitude')
    plt.title('Delineated Catchment', size=14)
    return fig


@app.function
def d8_channels(grid, branches):
    sns.set_palette('husl')
    fig, ax = plt.subplots(figsize=(8.5, 6.5))
    plt.xlim(grid.bbox[0], grid.bbox[2])
    plt.ylim(grid.bbox[1], grid.bbox[3])
    ax.set_aspect('equal')
    for branch in branches['features']:
        line = np.asarray(branch['geometry']['coordinates'])
        plt.plot(line[:, 0], line[:, 1])
        _ = plt.title('D8 channels', size=14)
    return fig


@app.function
def distance_to_outlet(grid, dist):
    fig, ax = plt.subplots(figsize=(8, 6))
    fig.patch.set_alpha(0)
    plt.grid('on', zorder=0)
    im = ax.imshow(dist, extent=grid.extent, zorder=2, cmap='cubehelix_r')
    plt.colorbar(im, ax=ax, label='Distance to outlet (cells)')
    plt.xlabel('Longitude')
    plt.ylabel('Latitude')
    plt.title('Flow Distance', size=14)
    return fig


if __name__ == "__main__":
    app.run()
