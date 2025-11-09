from datetime import datetime
ISO_FMT = "%Y-%m-%dT%H:%M:%SZ"
def iso_now():
    return datetime.utcnow().strftime(ISO_FMT)
