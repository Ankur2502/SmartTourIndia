"""Experimental weights: experience, weather penalty, travel, waiting, spread."""
PROFILES = {
    'route': (0,0,1,0,0),
    'experience': (2,0,1,0,0),
    'waiting': (0,0,1,1,0),
    'experience_waiting': (2,0,1,1,0),
    'context': (2,2,1,1,1),
    'coverage_first': (2,2,1,1,1),
}
