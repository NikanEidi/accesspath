"""Real ward-level noise-complaint counts for Toronto's 25-ward model.

Source: City of Toronto staff report "Implementation Review of the Noise
By-Law", Attachment F, Table 1 "Noise Service Requests (Complaints) by Year
and Ward (January 1, 2020 - November 30, 2023)":
https://www.toronto.ca/legdocs/mmis/2024/ec/bgrd/backgroundfile-241786.pdf

These are real published 311 noise-complaint counts, not synthetic/estimated
values. The granularity is coarse on purpose and on principle: this is a
ward (a city-council-sized area, often several km across), not a point --
unlike the pedestrian-volume data used for crowding (module 11), there is no
real point-level noise dataset for Toronto. See notes/15 for why I didn't
try to fake finer resolution than the real data actually has.

Keyed by AREA_SHORT_CODE, matching the "City Wards" open-data boundaries
(package "city-wards") so a ward name/geometry lookup and this count lookup
use the same ward id.
"""

WARD_NOISE_COMPLAINTS_BY_YEAR = {
    "01": [338, 527, 478, 430],
    "02": [318, 428, 497, 423],
    "03": [663, 741, 904, 819],
    "04": [557, 788, 954, 906],
    "05": [682, 806, 812, 716],
    "06": [361, 459, 556, 451],
    "07": [470, 552, 491, 458],
    "08": [513, 648, 818, 734],
    "09": [795, 971, 1103, 1093],
    "10": [1581, 2112, 2556, 1913],
    "11": [1163, 1523, 1630, 1540],
    "12": [593, 808, 872, 948],
    "13": [875, 1233, 1697, 1472],
    "14": [670, 1026, 925, 881],
    "15": [269, 480, 478, 496],
    "16": [289, 380, 487, 343],
    "17": [223, 326, 384, 372],
    "18": [411, 444, 619, 501],
    "19": [542, 682, 750, 703],
    "20": [507, 595, 632, 667],
    "21": [340, 416, 457, 417],
    "22": [170, 291, 236, 290],
    "23": [160, 252, 227, 207],
    "24": [329, 393, 465, 410],
    "25": [376, 425, 397, 474],
}


def average_noise_complaints():
    """Average each ward's 2020-2023 counts into one number per ward.

    Averaged across years for the same reason crowding_level() averages its
    two endpoints: a single year is a noisier sample than a multi-year
    average, and I don't want one unusually loud (or quiet) year to decide
    a ward's bucket.
    """
    return {
        ward: sum(years) / len(years)
        for ward, years in WARD_NOISE_COMPLAINTS_BY_YEAR.items()
    }
