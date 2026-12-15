"""Reproduce the supplemental fixed-schedule slices from complete national files."""
import argparse
from datetime import date
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from validation.archive.extract import select, include_stations, select_transfers, digest
from validation.holiday26.assisted import rows

HERE = Path(__file__).parent
ORIGINAL = {
    '20261212': 'a57e94feb7da7c9b0a42ecbe1afb692b844492448a4e16f74171ba9d34803d74',
    '20261214': 'e6ddf9bb23db47ae21ee6c4ad9643bead3c6f5b170938d072bff727ac5257bac',
}
BLEKINGE = 'Blekingetrafiken'
KRONOBERG = 'Länstrafiken Kronoberg'
OPERATORS = {
    'blekinge': ('258', BLEKINGE, {'1', '2', '4', '7', '8', '129', '150', '174', '370'}),
    'kronoberg': ('255', KRONOBERG, {'240'}),
}


def subset(path, stamp, region):
    if digest(path) != ORIGINAL[stamp]:
        raise ValueError(f'Unexpected national archive for {stamp}')
    agency, name, lines = OPERATORS[region]
    with ZipFile(path) as source, BytesIO() as data:
        if 'frequencies.txt' in source.namelist():
            raise ValueError('Non-fixed service')
        routes = {r['route_id']: r['route_short_name'] for r in rows(source, 'routes')
                  if r['route_short_name'] in lines and r['agency_id'] == agency}
        if set(routes.values()) != lines:
            raise ValueError('Incomplete route coverage')
        if region == 'kronoberg' and set(routes) != {'76110000000004220-240'}:
            raise ValueError('Kronoberg line 240 unavailable')
        with ZipFile(data, 'w') as target:
            def keep(table, key, values, *fields):
                return select(source, target, table, key, values, fields)

            keep('feed_info', 'feed_version', {date.fromisoformat(stamp).isoformat()})
            agencies, = keep('agency', 'agency_id', {agency}, 'agency_name')
            if agencies != {name}:
                raise ValueError('Unrecognized operator')
            keep('routes', 'route_id', routes)
            trips, services = keep('trips', 'route_id', routes, 'trip_id', 'service_id')
            stops, served = keep('stop_times', 'trip_id', trips, 'stop_id', 'trip_id')
            stops = include_stations(source, stops)
            defined, = keep('stops', 'stop_id', stops, 'stop_id')
            base, = keep('calendar', 'service_id', services, 'service_id')
            exceptions, = keep('calendar_dates', 'service_id', services, 'service_id')
            if trips != served or stops != defined or services != base | exceptions:
                raise ValueError('Incomplete trip, service or stop references')
            select_transfers(source, target, trips, stops, routes)
            for entry in target.infolist():
                entry.create_system = 0
        return data.getvalue()


def compare(stamp, source):
    for region in ('kronoberg', 'blekinge') if stamp == '20261214' else ('kronoberg',):
        path = HERE / 'residual' / f'{region}-{stamp}.zip'
        if subset(source, stamp, region) != path.read_bytes():
            raise ValueError('Different timetable slice for ' + path.name)
        print(path.name, digest(path))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('dec12', type=Path)
    cli.add_argument('dec14', type=Path)
    opts = cli.parse_args()
    compare('20261212', opts.dec12)
    compare('20261214', opts.dec14)
