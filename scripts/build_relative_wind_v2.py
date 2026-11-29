"""Classify relative wind only from verified geographic bearings."""
import math

def relative_wind(speed,from_bearing,start_bearing):
    if type(speed) not in (float,int) or not math.isfinite(speed) or speed<0:raise ValueError('Invalid speed')
    if speed==0:return 'calm'
    if from_bearing is None or start_bearing is None:return None
    for v in (from_bearing,start_bearing):
        if type(v) not in (float,int) or not math.isfinite(v) or not 0<=v<360:raise ValueError('Invalid bearing')
    angle=(from_bearing-start_bearing+180)%360-180
    if abs(angle)<=45:return 'head'
    if abs(angle)>=135:return 'tail'
    return 'from_right' if angle>0 else 'from_left'
