# Faces of the Past Machine Learning Pipeline

## Detection

Face detection step of pipeline.

## Setup

You need to do this only once per computer. Both supporting scripts below need it.

1. Check that you have **Python 3.11 or later**:

   ```bash
   python --version
   ```

2. Open a terminal and go to the root folder of this repository (the folder that contains `pyproject.toml`).

3. Create a virtual environment. This is a separate, clean Python installation for this project only:

   ```bash
   python -m venv .venv
   ```

4. Activate it. You must do this **every time** you open a new terminal:

   ```bash
   # macOS / Linux
   source .venv/bin/activate

   # Windows (PowerShell)
   .venv\Scripts\Activate.ps1
   ```

   When it is active, your terminal prompt starts with `(.venv)`.

5. Install the project and its dependencies:

   ```bash
   pip install -e .
   ```

   This step is required. The scripts import settings (folder locations) from the `detection` package
   (`detection/conf.py`), and they only find that package after you install it.

## Supporting Scripts

### Rename Paintings

`rename_paintings.py` changes the names of painting images from the Faces of the Past format in
the [dataset](https://github.com/Faces-of-the-past/dataset)
repository to the format used by the previous work by [Sebastian Bunda](https://github.com/stbunda/ArtFace-RKD):

| Old name (Faces of the Past)                   | New name (previous work)                                 |
|------------------------------------------------|----------------------------------------------------------|
| `rkd<priref>_<occ><ext>`, e.g. `rkd1599_1.jpg` | `<media.original_file_name><ext>`, e.g. `0000146491.jpg` |

- `<priref>` is the ID of the record (painting) in the RKD database.
- `<occ>` says which image of that record it is (1 = first image, 2 = second image, …).
- `<media.original_file_name>` is the media file name that the Adlib XML export lists for that image.

The script uses the Adlib XML export to look up the new name for each old name. It **copies** the images; it never
moves or changes the originals. It also writes a **mapping CSV** with every old name, new name and result, so you can
trace (and if needed, reverse) the renaming.

#### What you need before you start

- **An Adlib XML export** from RKD, for example `input.xml`, that contains the records of your images.
- **The images to rename**, with names like `rkd1599_1.jpg`. Allowed file types: `.jpg`, `.jpeg`, `.png`, `.tif`,
  `.tiff`, `.jp2`.

#### Step 1: Set up the project

Follow the [Setup](#setup) section above if you have not done so yet. Make sure the virtual environment is active (your
prompt starts with `(.venv)`) before you run the commands below.

#### Step 2: Put the files in place

The script reads and writes in **fixed folders** inside the data folder. The data folder is set as `BASE_DATA_DIR`
in `detection/conf.py`.

```
<BASE_DATA_DIR>/
├── paintings_to_change/      <- put the images to rename here (subfolders are allowed)
│   ├── rkd1599_1.jpg
│   └── batch2/
│       └── rkd1600_2.jpg
└── output_paintings_name/    <- the renamed copies and the mapping CSV appear here (created for you)
```

> **Important:** the folder names use underscores (`paintings_to_change`), not hyphens.

Put the XML export in the `data/` folder of the repository, for example `data/input.xml`.

> **Important:** the script builds the mapping file name from the XML path. Use either `data/input.xml` or
> `input.xml` (when the XML is in the folder you run the command from). Other paths, such as
> `exports/input.xml` or `../data/input.xml`, cause an error or a wrong file name.

#### Step 3: Do a dry run first

A dry run shows what would be copied, but copies **nothing**:

```bash
python scripts/rename_paintings.py data/input.xml --dry-run
```

You will see output like this:

```
INFO 2513 media entries in data/subset.xml
INFO rkd1599_1.jpg -> 0000146491.jpg (dry-run)
INFO rkd1600_2.jpg -> 0000150022.jpg (dry-run)
...
INFO summary: {'dry-run': 240, 'skipped': 10}; mapping: .../output_paintings_name/rename_mapping-subset.csv
```

The dry run still writes the mapping CSV. Open it (in a spreadsheet program or a text editor) and check that:

- the number of rows matches the number of images you expect;
- the `status` column does not show `skipped` for images you need (see [Statuses](#statuses-in-the-mapping) below).

Skipped images are **not** shown in the terminal output; you only see them in the mapping CSV and in the summary.

#### Step 4: Copy and rename

Run the same command **without** `--dry-run`:

```bash
python scripts/rename_paintings.py data/input.xml
```

The renamed copies are saved in `<BASE_DATA_DIR>/output_paintings_name/`. The original files in
`paintings_to_change/` stay as they are.

By default, all copies go **directly** into the output folder, even when the originals are in subfolders.

#### Step 5: Check the result

At the end, the script prints a summary that counts each status, for example:

```
INFO summary: {'copied': 238, 'exists (identical)': 2, 'skipped': 10}; mapping: .../rename_mapping-subset.csv
```

The script exits with exit code:

- `0` when everything went fine (skipped images do not count as a failure);
- `1` when there was at least one `conflict` (see below);
- `2` when the `paintings_to_change` folder does not exist.

#### Step 5: Copy the paintings with the new name

Copy images from `<BASE_DATA_DIR>/output_paintings_name/` to `<BASE_DATA_DIR>/paintings` this way you can run the
`detection` python package.

#### Running it again

You can safely run the same command again. Images that were already copied get the status `exists (identical)`
and are not copied again. Each run **overwrites** the mapping CSV for that XML file.

#### Options

You can see all options with:

```bash
python scripts/rename_paintings.py --help
```

| Option           | Default | What it does                                         |
|------------------|---------|------------------------------------------------------|
| `xml` (required) | –       | Path to the Adlib XML export, e.g. `data/input.xml`. |
| `--dry-run`      | off     | Write the mapping CSV, but copy nothing.             |

#### The mapping

The mapping is a CSV file named `rename_mapping-<xml name>.csv`, saved in the output folder. It has one row per
image file found in `paintings_to_change`, with these columns:

| Column               | Meaning                                              |
|----------------------|------------------------------------------------------|
| `source`             | Path of the original image.                          |
| `priref`             | Record ID taken from the old name (`rkd<priref>_…`). |
| `occ`                | Image number taken from the old name (`…_<occ>`).    |
| `original_file_name` | New name (without extension) found in the XML.       |
| `target`             | Path of the renamed copy.                            |
| `status`             | What happened to this image; see below.              |

Keep the mapping together with the renamed images, so others can see where each file came from.

#### Statuses in the mapping

| Status                                           | Meaning and what to do                                                                                          |
|--------------------------------------------------|-----------------------------------------------------------------------------------------------------------------|
| `copied`                                         | The image was copied to its new name.                                                                           |
| `dry-run`                                        | The image would be copied (you used `--dry-run`).                                                               |
| `exists (identical)`                             | A file with the new name already exists and has the same content. Nothing to do.                                |
| `conflict: target exists with different content` | A file with the new name already exists but is **different**. It is not overwritten. Check both files by hand.  |
| `skipped: name not rkd<priref>_<occ>`            | The file name does not follow the old format (e.g. `painting.jpg` or `RKD1599_1.jpg`; `rkd` must be lowercase). |
| `skipped: no media in XML for this priref/occ`   | The XML has no image for this record and number. Check that you use the right XML export.                       |

#### Troubleshooting

| Problem                                                        | Likely cause and fix                                                                                               |
|----------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------|
| `ModuleNotFoundError: No module named 'detection'`             | The project is not installed, or the virtual environment is not active. See [Setup](#setup).                       |
| `ERROR input folder not found: …`                              | The folder `<BASE_DATA_DIR>/paintings_to_change` does not exist. Check the name (underscores) and `BASE_DATA_DIR`. |
| `FileNotFoundError` at the end, when writing the CSV           | The XML path has a folder other than `data/` in it. Use `data/input.xml`; see Step 2.                              |
| `FileNotFoundError` or `ParseError` at the start               | The XML path is wrong, or the file is not valid XML. Check the path and open the file to look at it.               |
| `WARNING duplicate media priref=… occ=… in XML, keeping first` | The XML lists the same image twice. The first name is used. Usually harmless; check the export if unsure.          |
| All images are `skipped: no media in XML …`                    | The XML export does not contain these records. Use the export that matches your images.                            |

### Download Media

`download_media.py` downloads painting images from the [RKD](https://rkd.nl) image server. It takes an Adlib XML
export as input and downloads the **first image of each record** in that export.

Besides the images, it writes a **manifest**: a CSV file with one row per record, saying what was downloaded, from
which URL, under which licence, and a SHA-256 checksum of the file. The manifest lets you (and others) check later
that the dataset is complete and unchanged.