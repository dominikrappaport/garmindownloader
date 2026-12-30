"""
Downloads Body Battery and Heartrate data from Garmin Connect.

The data is downloaded in chunks of one month (the longest time period supported by Garmin Connect) and
saved in one CSV file per month.
"""

import calendar
import csv
import datetime
import sys

import requests
from garmin_personal_api import (
    GarminPersonalApiClient,
    GarminPersonalApiError,
    PersonalApiAuthenticator,
    resolve_api_key,
)

from garmindownloader.constants import DATATYPE_TO_FUNCTION
from garmindownloader.exceptions import GarmindownloaderError


def create_api_session():
    """
    Create a Garmin Connect Personal API session.

    Exchanges the user's Personal API key for a short-lived access token. The
    key is read from the GARMIN_PERSONAL_API_KEY environment variable, or from
    ~/.config/garmin/connect-personal-api-key if the variable is not set.

    :return: Authenticated Garmin Connect Personal API client
    :raises GarmindownloaderError: If authentication fails or HTTP errors occur
    """
    try:
        with PersonalApiAuthenticator() as authenticator:
            token = authenticator.obtain_token(resolve_api_key())

        return GarminPersonalApiClient(token.access_token)
    except GarminPersonalApiError as exc:
        msg = (
            f"Error: {exc}\n"
            "If your API key is missing or has expired, run garminauthenticate."
        )
        raise (GarmindownloaderError(msg)) from exc
    except (requests.RequestException, OSError) as exc:
        msg = f"Error: {exc}"
        raise (GarmindownloaderError(msg)) from exc


def find_column(descriptors, name, key, default):
    """
    Find the position of a column in Garmin's array-based time series.

    Garmin describes the layout of each row in a separate descriptor list, and
    the number of columns can vary.

    :param descriptors: List of descriptor dictionaries, may be None
    :param name: Prefix of the descriptor fields ("" or "bodyBatteryValueDescriptor")
    :param key: Name of the column to look for
    :param default: Position to use if the column is not described
    :return: Index of the column within each row
    """
    index_field = f"{name}Index" if name else "index"
    key_field = f"{name}Key" if name else "key"

    for descriptor in descriptors or []:
        if descriptor.get(key_field) == key:
            return descriptor[index_field]

    return default


def fetch_bb_data(api, year, month):
    """
    Fetch Body Battery data from Garmin Connect for a specific month.

    Downloads Body Battery data for all days in the specified month, calculating
    daily statistics including charged/drained values and min/max readings.

    :param api: Authenticated Garmin Connect Personal API client
    :param year: The year to fetch data for
    :param month: The month to fetch data for (1-12)
    :return: Tuple containing list of Body Battery data dictionaries and output filename

    Each dictionary in the results list contains:
        - date: Date of the reading
        - charged: Amount of Body Battery charged
        - drained: Amount of Body Battery drained
        - max: Maximum Body Battery value for the day (or None if no data)
        - min: Minimum Body Battery value for the day (or None if no data)
    """
    filename = f"bb{year}{month:02d}.csv"
    results = []
    date_list = get_days_of_month(month, year)

    return_data = api.get_daily_body_battery(date_list[0], date_list[-1])

    for day in return_data or []:
        level = find_column(
            day.get("bodyBatteryValueDescriptorDTOList"),
            "bodyBatteryValueDescriptor",
            "bodyBatteryLevel",
            1,
        )
        readings = [row[level] for row in day.get("bodyBatteryValuesArray") or []]

        try:
            bbmax = max(readings)
        except (ValueError, TypeError):
            bbmax = None

        try:
            bbmin = min(readings)
        except (ValueError, TypeError):
            bbmin = None

        results.append({
            "date": day["date"],
            "charged": day.get("charged"),
            "drained": day.get("drained"),
            "max": bbmax,
            "min": bbmin,
        })

    return results, filename


def fetch_hr_data(api, year, month):
    """
    Fetch Heart Rate data from Garmin Connect for a specific month.

    Downloads all heart rate measurements for each day in the specified month,
    including timestamp and heart rate value for each reading.

    :param api: Authenticated Garmin Connect Personal API client
    :param year: The year to fetch data for
    :param month: The month to fetch data for (1-12)
    :return: Tuple containing list of heart rate data dictionaries and output filename

    Each dictionary in the results list contains:
        - timestamp: DateTime of the heart rate reading
        - heartrate: Heart rate value in beats per minute
    """
    filename = f"hr{year}{month:02d}.csv"
    results = []
    date_list = get_days_of_month(month, year)

    for current_day in date_list:
        return_data = api.get_daily_heart_rate(current_day) or {}
        descriptors = return_data.get("heartRateValueDescriptors")
        timestamp = find_column(descriptors, "", "timestamp", 0)
        heart_rate = find_column(descriptors, "", "heartrate", 1)

        for row in return_data.get("heartRateValues") or []:
            results.append({
                "timestamp": datetime.datetime.fromtimestamp(row[timestamp] // 1000),
                "heartrate": row[heart_rate],
            })

    return results, filename


def get_days_of_month(month, year):
    """
    Generate a list of all days in the specified month.

    Creates a list of datetime.date objects for each day in the given month,
    up to either the last day of the month or today's date (whichever is earlier).

    :param month: The month (1-12)
    :param year: The year
    :return: List of date objects representing each day in the month range
    """
    today = datetime.date.today()
    last_day_of_month = calendar.monthrange(year, month)[1]
    end_of_month = datetime.date(year, month, last_day_of_month)

    from_date = datetime.date(year, month, 1)
    to_date = min(today, end_of_month)

    # Generate list of all days including end date
    date_list = [
        from_date + datetime.timedelta(days=i)
        for i in range((to_date - from_date).days + 1)
    ]
    return date_list


def write_data(data, filename, fieldnames):
    """
    Write data to a CSV file.

    Creates a CSV file with the specified fieldnames and writes all data rows.
    Any extra fields in the data dictionaries that don't match fieldnames are ignored.

    :param data: List of dictionaries containing the data to write
    :param filename: Name of the output CSV file
    :param fieldnames: List of field names to use as CSV headers
    :raises GarmindownloaderError: If file writing fails due to I/O or CSV errors
    """
    try:
        with open(filename, "w", encoding="utf-8") as csvfile:
            writer = csv.DictWriter(
                csvfile, fieldnames=fieldnames, extrasaction="ignore"
            )
            writer.writeheader()
            writer.writerows(data)
    except (OSError, csv.Error) as exc:
        msg = f"Error writing CSV file: {exc}"
        raise (GarmindownloaderError(msg)) from exc


def fetch_data(year, months, datatype):
    """
    Fetch and save Garmin data for specified months and data types.

    Creates an authenticated API session and downloads the requested data types
    (Body Battery and/or Heart Rate) for all specified months. Each month's data
    is saved to a separate CSV file.

    :param year: The year to fetch data for
    :param months: List of months to fetch data for (1-12)
    :param datatype: List of data types to fetch ('bb' for Body Battery, 'hr' for Heart Rate)
    :raises GarmindownloaderError: If API session creation or data writing fails
    """
    api = create_api_session()

    for dt in datatype:
        func = DATATYPE_TO_FUNCTION[dt]["func"]
        fieldnames = DATATYPE_TO_FUNCTION[dt]["fieldnames"]

        for month in months:
            data, filename = getattr(sys.modules[__name__], func)(api, year, month)

            write_data(data, filename, fieldnames)
