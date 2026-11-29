"""Gate reference tide data on independently reviewed venue metadata."""
from build_tide_context_v2 import build_context

def venue_tide(metadata, prediction, at):
    if metadata.get('tidal_influence') is not True or metadata.get('reviewed') is not True:
        return None
    if not metadata.get('evidence_url') or not metadata.get('station_name'):
        return None
    if not metadata.get('station') or prediction.get('station')!=metadata['station']:
        return None
    if prediction.get('kind')!='prediction':
        return None
    context=build_context(prediction['date'],prediction['station'],prediction['samples'],at,prediction['kind'],prediction['datum'])
    return dict(context,venue=metadata['venue'],station_name=metadata['station_name'],samples=prediction['samples'],extrema=prediction['extrema'],reference_only=True,source='JMA')
