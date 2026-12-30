# Garmindownloader

## Author

Dominik Rappaport, dominik@rappaport.at

## Motivation

For comprehensive statistical analysis, it is advisable to download Garmin data to a local computer. This is particularly 
important because Garmin aggregates historical data after a certain period. The script retrieves both Body Battery and 
heart rate data from Garmin and stores them in CSV format. Since Garmin allows downloading a maximum of one month of 
data per request, the script automatically generates a separate CSV file for each month.

## Installation

The garmindownloader is distributed as a Python package. Several installation methods are available.

### Using pip

Executing `pip` installs the package in your current Python environment. Global installation was once possible, but
modern Linux distributions no longer permit this approach.

```bash
pip install garmindownloader
```

### Using pipx or uv

Both `pipx` and `uv` enable global tool installation. The package can be installed as follows:

```bash
pipx install garmindownloader
```

or

```bash
uv tool install garmindownloader
```

These steps assume you are using [uv](https://github.com/astral-sh/uv) as your package and project manager.

## Usage

### Authentication

The script reads your data through the official
[Garmin Connect Personal API](https://developer.garmin.com/gc-developer-program/personal/personal-api). You need an API
key, which you create in your
[Garmin Connect settings](https://connect.garmin.com/app/settings/personalApiToken). Garmin displays the key only once,
so copy it right away. Then store it by running the authenticate script.

```bash
garminauthenticate
```

The script asks for the API key, verifies it with Garmin and saves it to `~/.config/garmin/connect-personal-api-key`.
Alternatively, provide the key in the environment variable `GARMIN_PERSONAL_API_KEY`, which takes precedence over the
file.

API keys expire after 30, 90, 180 or 365 days, depending on what you selected. Once a key has expired, create a new one
and run `garminauthenticate` again.

#### Upgrading from version 0.1

Earlier versions logged in with your Garmin Connect password through the now deprecated Garth library. The tokens in
`~/.garth` and the environment variable `GARMINTOKENS` are no longer used, so you can delete them. The CSV files keep
their names and format. Python 3.12 or later is now required.

Once that is done the script can be run as follows. You specify a year and a month or a range of months and
if you want Body Battery data or heart rate data (or both).

```bash
garmindownloader <year> <month(s)> --datatype <datatype>
```

Examples:

```bash
garmindownloader --datatype hr 2025 9
garmindownloader --datatype bb,hr 2025 7-8
garmindownloader --datatype hr 2025 1
```

The script generates for each month a separate CSV file. For Body Battery, the files are names `bb<year><month>.csv`.
For heart rate data, the files are named `hr<year><month>.csv`.