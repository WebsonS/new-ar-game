"""Hask's clips: key poses -> eased controls -> IK -> cloth springs. python anim.py -> /tmp/bl/anim.npz (one matrix per bone and frame)"""
import sys
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation as Rot
import rig
from rig import *

FPS = 30
Z = V(0, 0, 1)
sweep = lambda a: tuple(np.cross(Z, a))                                         # edge that leads a swing from his right to his left
# x: + bows forward, y: + leans to his left, z: + turns to his left. Foot pitch + lifts the heel. drag: blade corner stays on the floor. sink: how deep it may bite
IDLE = dict(hips=(.0, .03, -.10), hipr=(5, 0, -16), spine=(9, -3, 2), head=(-9, -3, 14), claviL=(0, 0, 0), claviR=(0, 0, 0), footL=(.11, -.17, 0), footR=(-.12, .17, 0), footrL=(0, 0, 6), footrR=(0, 0, -34),
            wpos=(-.72, .10, 1.06), waxis=(-.66, .52, -.54), wedge=(0, 0, -1), lh=(.66, -.30, 1.30), lhdir=(.05, -.45, -1), curlL=.30, grip2=0, drag=1, sink=0,
            elbowL=(.8, .55, -.6), elbowR=(-.8, .55, -.6))
P = lambda t, **k: (t, k)
RESET = lambda t: (t, None)

CLIPS = dict(
    Idle=[RESET(0), P(1.1, hips=(.035, .02, -.125), spine=(12, -1, 4), head=(-10, -2, 4), lh=(.68, -.27, 1.27), wpos=(-.70, .10, 1.045)),
               P(2.3, hips=(-.035, .04, -.09), hipr=(5, -1, -19), spine=(7, -4, 0), head=(-8, -5, 22), lh=(.65, -.32, 1.32), wpos=(-.745, .09, 1.075), waxis=(-.70, .47, -.54)),
               P(3.3, hips=(-.01, .03, -.115), spine=(10, -3, 2), head=(-10, -4, 18), waxis=(-.68, .50, -.54)), RESET(4.0)],
    Salute=[RESET(0), P(.55, hips=(-.03, .06, -.13), spine=(12, -4, -6), head=(4, 0, 8), wpos=(-.74, -.14, 1.15), waxis=(-.80, -.45, -.40), wedge=(-.4, 0, -1)),
                 P(1.0, hips=(0, .02, -.05), hipr=(2, 0, -6), spine=(2, -2, 0), footR=(-.05, .02, 0), footrR=(0, 0, -20), footL=(.05, -.03, 0), wpos=(-.48, -.60, 1.40), waxis=(-.62, -.45, .64), wedge=(-.8, .0, -.6), drag=0, lh=(.50, -.42, 1.55)),
                 P(1.35, hips=(0, .0, -.01), hipr=(0, 0, 0), spine=(-4, 0, 2), head=(-6, 0, 0), wpos=(-.30, -.66, 1.52), waxis=(.0, -.10, 1), wedge=(-1, 0, 0), lh=(.10, -.27, 1.80), lhdir=(-1, -.15, .15), elbowL=(1, .1, -.5), curlL=1),
                 P(1.6, spine=(0, 0, 0), head=(10, 0, 0), wpos=(-.30, -.66, 1.50)),
                 P(2.4, hips=(0, .01, -.03), spine=(6, 0, 0), head=(20, 0, 0), wpos=(-.30, -.67, 1.44)),
                 P(2.85, hips=(-.02, .03, -.08), hipr=(3, 0, -10), spine=(4, -3, -6), head=(0, 0, 8), wpos=(-.55, -.55, 1.38), waxis=(-.85, -.35, .30), wedge=(-.4, 0, -1), lh=(.62, -.32, 1.30), lhdir=IDLE['lhdir'], elbowL=IDLE['elbowL'], curlL=.4),
                 P(3.25, hips=(0, .04, -.12), spine=(10, -4, -2), footR=IDLE['footR'], footrR=IDLE['footrR'], footL=IDLE['footL'], wpos=(-.74, -.08, 1.12), waxis=(-.88, .12, -.45), wedge=(0, 0, -1)), RESET(3.8)],
    GateSlam=[RESET(0), P(.40, hips=(-.05, .12, -.20), hipr=(8, 0, -26), spine=(14, -5, -14), head=(-12, 0, 26), wpos=(-.66, .02, 1.05), waxis=(-.90, .10, -.44)),
                   P(.72, hips=(-.03, .10, -.12), hipr=(0, -2, -14), spine=(0, -4, -8), head=(-6, 0, 14), wpos=(-.52, -.42, 1.55), waxis=(-.62, -.35, .70), wedge=(-.5, -.8, -.7), drag=0, grip2=.6, lh=(.1, -.5, 1.5), curlL=1),
                   P(1.02, hips=(.0, .15, -.03), hipr=(-6, 0, -4), spine=(-14, 0, 0), head=(12, 0, 4), claviR=(0, 10, 0), claviL=(0, -10, 0), wpos=(-.30, -.40, 2.36), waxis=(-.36, .30, .88), wedge=(0, -1, .3), grip2=1, elbowR=(-1, -.3, -.2), elbowL=(1, -.3, -.2)),
                   P(1.15, hips=(.0, .17, -.02), spine=(-19, 0, 0), wpos=(-.30, -.34, 2.42), waxis=(-.40, .52, .75)),
                   P(1.55, hips=(.0, .18, -.035), spine=(-22, 0, 0), head=(16, 0, 2), wpos=(-.30, -.31, 2.43), waxis=(-.42, .60, .68)),
                   P(1.66, hips=(.0, -.12, -.10), hipr=(8, 0, 6), spine=(0, 0, 2), head=(6, 0, 0), footR=(-.04, -.52, 0), footrR=(0, 0, -10), wpos=(-.24, -.74, 2.08), waxis=(-.18, -.55, .80), wedge=(0, -1, -.6)),
                   P(1.75, hips=(.0, -.30, -.34), hipr=(20, 0, 10), spine=(26, 0, 4), head=(-16, 0, -6), claviR=(0, 0, 0), claviL=(0, 0, 0), wpos=(-.10, -.98, .86), waxis=(.0, -.93, -.34), wedge=(0, -.3, -1), sink=.05, elbowR=(-1, .1, .0), elbowL=(1, .1, .0)),
                   P(1.85, hips=(.0, -.32, -.38), spine=(31, 0, 4), head=(-20, 0, -6), wpos=(-.10, -.98, .74), waxis=(.0, -.95, -.29)),
                   P(2.05, hips=(.0, -.30, -.35), spine=(28, 0, 4), head=(-20, 0, -4), wpos=(-.10, -.98, .78)),
                   P(2.75, hips=(.0, -.27, -.33), spine=(30, 0, 5), head=(-10, 0, -2)),
                   P(3.0, hips=(.0, -.12, -.36), hipr=(12, 0, 0), spine=(18, 0, -6), head=(-8, 0, 6), wpos=(-.20, -.80, .92), waxis=(-.10, -.93, -.36)),
                   P(3.4, hips=(.0, .04, -.18), hipr=(8, 0, -8), spine=(12, -3, -8), footR=(-.10, .14, 0), footrR=(0, 0, -30), wpos=(-.62, -.45, 1.08), waxis=(-.70, -.60, -.45), wedge=(0, 0, -1), sink=0, grip2=.2, lh=(.5, -.5, 1.35), curlL=.5, elbowL=IDLE['elbowL'], elbowR=IDLE['elbowR']),
                   P(3.75, grip2=0, wpos=(-.76, -.10, 1.09), waxis=(-.88, .10, -.45), drag=1, lh=(.64, -.32, 1.30)), RESET(4.3)],
    ThresholdSweep=[RESET(0), P(.45, hips=(-.10, .10, -.22), hipr=(8, -3, -30), spine=(12, -4, -16), head=(-10, 0, 38), wpos=(-.66, .28, 1.12), waxis=(-.50, .82, -.20), wedge=(-.7, -.4, -.6), drag=0, lh=(.50, -.52, 1.55)),
                         P(.95, hips=(-.13, .12, -.24), hipr=(6, -3, -38), spine=(10, -5, -28), head=(-8, 0, 50), wpos=(-.62, .42, 1.38), waxis=(-.30, .95, .06), wedge=sweep((-.3, .95, 0)), lh=(.45, -.58, 1.62)),
                         P(1.12, hips=(-.13, .12, -.25), spine=(10, -5, -32), wpos=(-.60, .45, 1.40), waxis=(-.22, .97, .08), wedge=sweep((-.22, .97, 0))),
                         P(1.24, hips=(-.02, -.10, -.27), hipr=(10, 0, -14), spine=(12, -2, -20), head=(-8, 0, 28), footL=(.14, -.42, 0), footrL=(0, 0, 14), wpos=(-.88, -.12, 1.22), waxis=(-.92, .38, -.02), wedge=sweep((-.92, .38, 0)), lh=(.70, -.30, 1.50)),
                         P(1.32, hipr=(12, 2, 8), spine=(13, 0, 0), head=(-10, 0, 4), hips=(.05, -.20, -.28), wpos=(-.52, -.80, 1.10), waxis=(-.55, -.83, -.06), wedge=sweep((-.55, -.83, 0)), lh=(.80, -.05, 1.45)),
                         P(1.41, hipr=(12, 3, 26), spine=(14, 2, 18), head=(-10, 0, -24), hips=(.09, -.22, -.27), wpos=(.16, -.92, 1.08), waxis=(.52, -.85, -.05), wedge=sweep((.52, -.85, 0)), lh=(.86, .15, 1.40)),
                         P(1.55, hipr=(10, 4, 34), spine=(12, 3, 32), head=(-10, 0, -44), hips=(.11, -.20, -.25), wpos=(.52, -.58, 1.16), waxis=(.98, -.12, .04), wedge=sweep((.98, -.12, 0)), lh=(.88, .20, 1.36)),
                         P(1.72, spine=(11, 3, 36), wpos=(.56, -.46, 1.19), waxis=(.97, .20, .06), wedge=sweep((.97, .2, 0))),
                         P(2.35, hips=(.08, -.17, -.29), hipr=(12, 2, 28), spine=(18, 2, 28), head=(-14, 0, -30), wpos=(.50, -.58, 1.02), waxis=(.90, -.25, -.28), wedge=(.3, .6, -.7), lh=(.80, .05, 1.36)),
                         P(2.80, hips=(.03, -.06, -.20), hipr=(8, 0, 4), spine=(12, 0, 0), head=(-10, 0, 4), wpos=(-.35, -.76, 1.08), waxis=(-.35, -.82, -.42), wedge=(0, -.4, -1), lh=(.70, -.28, 1.36)),
                         P(3.15, footL=IDLE['footL'], footrL=IDLE['footrL'], hips=(0, .03, -.14), hipr=(6, 0, -10), wpos=(-.78, -.16, 1.10), waxis=(-.90, .02, -.45), wedge=(0, 0, -1), drag=1), RESET(3.7)],
    DragAndRise=[RESET(0), P(.50, hips=(-.10, .14, -.32), hipr=(16, -2, -34), spine=(20, -6, -16), head=(-22, 0, 42), wpos=(-.68, .30, .92), waxis=(-.42, .80, -.44), wedge=(-.4, 0, -1), lh=(.55, -.55, 1.50)),
                      P(.95, hips=(-.11, .16, -.37), hipr=(18, -2, -40), spine=(22, -6, -22), head=(-24, 0, 50), wpos=(-.62, .40, .88), waxis=(-.30, .86, -.42), lh=(.48, -.60, 1.56)),
                      P(1.12, spine=(22, -6, -24), wpos=(-.61, .42, .87), waxis=(-.26, .88, -.41), wedge=(-.8, 0, -.7)),
                      P(1.30, hips=(-.02, -.10, -.36), hipr=(18, 0, -18), spine=(20, -4, -16), head=(-20, 0, 28), footL=(.13, -.50, 0), footrL=(0, 0, 12), wpos=(-.86, -.06, .84), waxis=(-.90, .22, -.38), wedge=(-.2, -.8, -.5), lh=(.70, -.30, 1.50)),
                      P(1.42, hips=(.03, -.26, -.32), hipr=(14, 0, 2), spine=(16, 0, 0), head=(-16, 0, 6), wpos=(-.50, -.80, .84), waxis=(-.42, -.84, -.36), wedge=(.7, -.6, .1), sink=.02, lh=(.55, -.45, 1.45), curlL=1),
                      P(1.52, hips=(.05, -.26, -.25), hipr=(4, 2, 14), spine=(2, 2, 10), head=(-2, 0, -8), wpos=(-.10, -.98, 1.45), waxis=(-.05, -.95, .30), wedge=(.2, .3, 1), drag=0, sink=0, lh=(.74, -.25, 1.40), elbowR=(-1, .2, -.4)),
                      P(1.62, hips=(.06, -.30, -.04), hipr=(-4, 3, 22), spine=(-8, 3, 14), head=(8, 0, -14), footrR=(28, 0, -20), wpos=(.10, -.78, 2.05), waxis=(.30, -.42, .86), wedge=(.1, .9, .4), grip2=0, lh=(.86, -.05, 1.35), curlL=.4),
                      P(1.76, hips=(.06, -.27, -.02), spine=(-12, 4, 18), wpos=(.20, -.62, 2.18), waxis=(.62, -.12, .78), wedge=(.5, .8, -.3)),
                      P(1.95, spine=(-13, 4, 20), wpos=(.22, -.58, 2.18), waxis=(.70, -.02, .71), wedge=(.5, .8, -.4)),
                      P(2.45, hips=(.05, -.24, -.14), hipr=(4, 2, 16), spine=(4, 3, 16), head=(-4, 0, -10), footrR=(0, 0, -34), wpos=(.22, -.80, 1.62), waxis=(.55, -.62, .45), wedge=(.7, .7, -.2)),
                      P(2.85, hips=(.02, -.10, -.22), hipr=(8, 0, 0), spine=(14, 0, 0), head=(-10, 0, 4), wpos=(-.30, -.82, 1.12), waxis=(-.30, -.85, -.35), wedge=(.4, -.3, -.8), lh=(.68, -.30, 1.34), elbowR=IDLE['elbowR']),
                      P(3.25, footL=IDLE['footL'], footrL=IDLE['footrL'], hips=(0, .03, -.15), hipr=(6, 0, -10), wpos=(-.78, -.16, 1.10), waxis=(-.90, .02, -.45), wedge=(0, 0, -1), drag=1), RESET(3.8)],
    ShoulderBar=[RESET(0), P(.45, hips=(-.06, .20, -.24), hipr=(10, 0, -36), spine=(14, -2, -14), head=(-12, 0, 46), wpos=(-.52, .46, 1.02), waxis=(-.45, .78, -.45), lh=(.42, -.42, 1.52), claviL=(0, -8, 0), curlL=1),
                      P(.92, hips=(-.07, .25, -.34), hipr=(16, 0, -40), spine=(20, -2, -14), head=(-22, 0, 48), wpos=(-.44, .56, .94), lh=(.34, -.42, 1.58)),
                      P(1.02, hips=(-.07, .26, -.36), spine=(21, -2, -15)),
                      P(1.12, hips=(-.03, -.10, -.30), hipr=(24, 6, -38), spine=(24, 4, -14), footL=(.10, -.86, 0), footrL=(0, 0, 0), wpos=(-.56, .28, .96), waxis=(-.40, .82, -.40)),
                      P(1.22, hips=(-.02, -.58, -.34), hipr=(26, 8, -38), spine=(22, 8, -16), head=(-26, 0, 46), footrR=(34, 0, -30), wpos=(-.46, .06, .98), waxis=(-.30, .86, -.40), claviL=(0, -14, -10)),
                      P(1.36, hips=(-.02, -.62, -.36), hipr=(28, 7, -37), wpos=(-.52, -.02, .96), waxis=(-.42, .80, -.42)),
                      P(1.85, hips=(-.02, -.54, -.38), hipr=(24, 4, -30), spine=(22, 2, -10), head=(-18, 0, 34), claviL=(0, 0, 0), wpos=(-.62, -.10, .94), waxis=(-.55, .70, -.44)),
                      P(2.35, hips=(.0, -.10, -.22), hipr=(10, 0, -26), spine=(14, -2, -4), head=(-10, 0, 24), footL=IDLE['footL'], footrL=IDLE['footrL'], footrR=(0, 0, -34), wpos=(-.70, .06, 1.02), lh=(.62, -.34, 1.36), curlL=.4), RESET(2.9)],
    TwoTolls=[RESET(0), P(.45, hips=(-.08, .12, -.18), hipr=(4, -3, -28), spine=(6, -5, -14), head=(-6, 0, 34), wpos=(-.82, .02, 1.42), waxis=(-.80, .45, .30), wedge=(-.5, -.8, -.2), drag=0, lh=(.52, -.50, 1.52)),
                   P(.92, hips=(-.10, .15, -.16), hipr=(0, -4, -34), spine=(-4, -7, -20), head=(0, 0, 44), claviR=(0, 10, 0), wpos=(-.70, .04, 1.98), waxis=(-.42, .62, .66), wedge=(-.55, -.80, .3), lh=(.44, -.56, 1.60)),
                   P(1.06, spine=(-6, -7, -23), wpos=(-.68, .07, 2.02), waxis=(-.36, .70, .62)),
                   P(1.17, hips=(-.02, -.06, -.20), hipr=(10, 0, -8), spine=(8, 0, -6), head=(-8, 0, 14), claviR=(0, 0, 0), footL=(.13, -.40, 0), footrL=(0, 0, 14), wpos=(-.74, -.62, 1.66), waxis=(-.60, -.68, .30), wedge=(.45, -.45, -.65), lh=(.74, -.25, 1.46)),
                   P(1.27, hips=(.06, -.20, -.28), hipr=(16, 3, 18), spine=(20, 3, 12), head=(-16, 0, -14), wpos=(-.02, -.96, .98), waxis=(.30, -.88, -.32), wedge=(.7, .1, -.7), lh=(.84, .10, 1.42)),
                   P(1.40, hips=(.09, -.20, -.29), hipr=(16, 4, 28), spine=(21, 4, 24), head=(-16, 0, -34), wpos=(.46, -.62, .98), waxis=(.90, -.30, -.30), wedge=(.3, .85, -.4), lh=(.84, .16, 1.40)),
                   P(1.60, spine=(20, 4, 28), wpos=(.50, -.54, 1.02), waxis=(.95, -.02, -.28), wedge=(.1, .95, -.3)),
                   P(2.05, hips=(.10, -.10, -.26), hipr=(8, 3, 36), spine=(8, 4, 34), head=(-10, 0, -52), wpos=(.42, -.50, 1.42), waxis=(.86, .42, .16), wedge=(.42, -.86, 0), lh=(.80, .16, 1.42)),
                   P(2.45, hips=(.11, -.08, -.27), spine=(7, 4, 39), wpos=(.40, -.48, 1.46), waxis=(.80, .52, .18), wedge=(.52, -.80, 0)),
                   P(2.56, hips=(.02, -.24, -.28), hipr=(12, 0, 12), spine=(12, 0, 14), head=(-10, 0, -20), footR=(-.12, -.38, 0), footrR=(0, 0, -20), wpos=(.28, -.88, 1.24), waxis=(.62, -.78, .02), wedge=(-.78, -.62, 0), lh=(.80, -.10, 1.46)),
                   P(2.65, hips=(-.04, -.32, -.28), hipr=(12, -2, -12), spine=(12, -2, -8), head=(-10, 0, 14), wpos=(-.50, -1.0, 1.14), waxis=(-.50, -.86, -.03), wedge=(-.86, .50, 0), lh=(.62, -.35, 1.50)),
                   P(2.78, hips=(-.09, -.30, -.26), hipr=(10, -4, -28), spine=(10, -4, -26), head=(-8, 0, 42), wpos=(-.92, -.36, 1.20), waxis=(-.98, .10, .02), wedge=(.10, .98, 0), lh=(.46, -.50, 1.54)),
                   P(2.94, spine=(10, -4, -30), wpos=(-.90, -.22, 1.22), waxis=(-.90, .42, .04), wedge=(.42, .90, 0)),
                   P(3.45, hips=(-.06, -.24, -.30), hipr=(12, -2, -22), spine=(18, -2, -12), head=(-14, 0, 26), wpos=(-.84, -.16, 1.04), waxis=(-.88, .30, -.36), wedge=(-.1, .5, -.9), sink=0, lh=(.62, -.34, 1.38)),
                   P(3.95, hips=(-.02, -.02, -.18), hipr=(7, 0, -17), spine=(12, -3, -2), head=(-10, 0, 16), footL=IDLE['footL'], footrL=IDLE['footrL'], wedge=(0, 0, -1), drag=1, wpos=(-.76, .0, 1.07), waxis=(-.74, .42, -.52)),
                   P(4.35, footR=IDLE['footR'], footrR=IDLE['footrR'], hips=(.0, .02, -.14)), RESET(4.7)],
    Kneel=[RESET(0), P(.16, hips=(-.03, .16, -.10), hipr=(-10, -4, -6), spine=(-16, -6, 4), head=(-20, -6, 0), wpos=(-.78, -.06, 1.20), waxis=(-.85, -.20, -.45), lh=(.90, -.20, 1.50)),
                  P(.40, hips=(-.06, .10, -.34), hipr=(8, -4, -10), spine=(14, -6, -4), head=(10, 0, 0), footR=(-.06, .40, 0), footrR=(35, 0, -14), wpos=(-.66, -.58, 1.50), waxis=(-.25, -.20, -.95), wedge=(-1, 0, 0), drag=0, sink=.05, lh=(.80, -.30, 1.40)),
                  P(.66, hips=(-.08, .04, -.755), hipr=(16, -4, -8), spine=(18, -6, -4), head=(10, -4, 0), footR=(-.05, .57, .02), footrR=(68, 0, -6), footL=(.10, -.36, 0), wpos=(-.56, -.70, 1.40), waxis=(-.10, -.12, -1), sink=.42, lh=(.42, -.46, 1.36), curlL=.5),
                  P(.82, hips=(-.08, .03, -.77), spine=(24, -7, -6), head=(14, -6, 0)),
                  P(1.5, spine=(19, -6, -4), head=(9, -5, 4)), P(2.2, spine=(23, -7, -5), head=(13, -7, 0)), P(2.9, spine=(20, -6, -3), head=(4, -4, 6)),
                  P(3.6, spine=(22, -5, -3), head=(-8, 0, 8)),
                  P(4.0, hips=(-.05, -.02, -.52), hipr=(18, -2, -8), spine=(26, -4, -4), head=(-14, 0, 8), footrR=(50, 0, -14), sink=.30, wpos=(-.60, -.66, 1.50)),
                  P(4.4, hips=(-.02, .03, -.20), hipr=(8, 0, -12), spine=(14, -3, -2), head=(-10, 0, 10), footR=IDLE['footR'], footrR=IDLE['footrR'], footL=IDLE['footL'], sink=.0, wpos=(-.74, -.34, 1.34), waxis=(-.62, -.35, -.70), wedge=(-.6, 0, -1), lh=(.62, -.36, 1.34)),
                  P(4.7, wpos=(-.76, -.05, 1.12), waxis=(-.85, .15, -.48), wedge=(0, 0, -1), drag=1), RESET(5.0)],
    Death=[RESET(0), P(.18, hips=(-.02, .20, -.08), hipr=(-14, -5, -4), spine=(-22, -6, 4), head=(-26, -8, 0), wpos=(-.80, -.06, 1.24), waxis=(-.85, -.20, -.45), lh=(.95, -.10, 1.60)),
                P(.55, hips=(.04, .26, -.22), hipr=(4, 4, 0), spine=(8, 6, 4), head=(6, 6, 0), footL=(.10, .16, 0), wpos=(-.66, -.40, 1.42), waxis=(-.35, -.40, -.85), wedge=(-1, 0, 0), drag=0, lh=(.70, -.35, 1.45)),
                P(1.0, hips=(-.02, .10, -.24), hipr=(10, -2, 0), spine=(12, -2, 0), head=(-4, 0, 0), footR=(-.05, -.14, 0), footrR=(0, 0, -12), wpos=(-.22, -.82, 1.78), waxis=(-.04, -.12, -1), sink=.10, grip2=.6, lh=(.2, -.5, 1.5), curlL=1),
                P(1.22, hips=(-.02, .02, -.34), spine=(22, 0, 0), head=(6, 0, 0), wpos=(-.12, -.80, 1.50), sink=.42, grip2=1),
                P(1.65, hips=(-.02, .02, -.34), spine=(18, 0, 0), head=(-14, 0, 0), wpos=(-.12, -.80, 1.52), sink=.42),
                P(2.05, hips=(-.03, .10, -.62), hipr=(14, 0, 0), spine=(22, 0, 0), head=(0, 0, 0), footR=(-.05, .42, 0), footrR=(56, 0, -6)),
                P(2.35, hips=(-.02, .08, -.76), hipr=(12, 0, 0), spine=(24, -2, 0), footR=(-.05, .62, .02), footrR=(70, 0, -4), footL=(.05, .30, 0), footrL=(40, 0, 4)),
                P(2.70, hips=(.0, .06, -.775), footL=(.05, .62, .02), footrL=(70, 0, 4), spine=(18, 0, 0), head=(-12, 0, 0)),
                P(3.35, spine=(15, 0, 0), head=(-16, 0, 0)), P(3.9, spine=(22, 2, 2), head=(6, 4, 2), hips=(.0, .08, -.80)),
                P(4.3, hips=(.0, .10, -.82), spine=(26, 3, 3), head=(18, 7, 4)), P(4.6, spine=(24, 3, 3), head=(15, 7, 4)), P(5.2, spine=(25, 3, 3), head=(17, 8, 4))],
)
CLIPS['Roar'] = [RESET(0), P(.55, hips=(-.03, .10, -.32), hipr=(14, 0, -16), spine=(28, -3, -2), head=(16, 0, 6), lh=(.34, -.50, 1.12), wpos=(-.70, .02, .98)),
                 P(.80, hips=(-.03, .11, -.34), spine=(31, -3, -3), head=(20, 0, 4)),
                 P(1.02, hips=(.0, .08, -.03), hipr=(-8, 0, -6), spine=(-20, 0, 2), head=(-24, 0, 6), lh=(.92, -.14, 1.72), wpos=(-.90, -.04, 1.34), waxis=(-.80, .10, -.59)),
                 P(1.25, spine=(-23, 2, 4), head=(-28, 5, 14)), P(1.50, spine=(-21, -2, 0), head=(-25, -5, -8)), P(1.80, spine=(-20, 0, 2), head=(-24, 3, 10)),
                 P(2.2, hips=(.0, .04, -.14), hipr=(6, 0, -14), spine=(12, -3, 0), head=(-10, 0, 12), lh=(.70, -.30, 1.32), wpos=(-.76, .08, 1.12), waxis=(-.72, .45, -.53)), RESET(2.5)]
CLIPS['Stagger'] = CLIPS['Kneel'][:2] + [P(.42, hips=(-.05, .20, -.24), hipr=(4, -4, -10), spine=(8, -6, -2), head=(8, -2, 4), footR=(-.06, .34, 0), footrR=(10, 0, -20)),
                                        P(.75, hips=(-.04, .18, -.28), spine=(18, -5, -4), head=(4, 0, 6)),
                                        P(1.15, hips=(-.01, .06, -.15), hipr=(6, 0, -14), spine=(12, -3, 0), head=(-8, 0, 12), footR=IDLE['footR'], footrR=IDLE['footrR']), RESET(1.5)]
CLIPS['OneToll'] = CLIPS['TwoTolls'][:8] + [P(2.10, hips=(.05, -.10, -.24), hipr=(10, 2, 14), spine=(16, 2, 12), head=(-12, 0, -8), wpos=(-.05, -.72, 1.02), waxis=(.20, -.85, -.48)),
                                           P(2.60, hips=(.0, .02, -.15), hipr=(6, 0, -10), spine=(12, -2, -2), head=(-10, 0, 12), wpos=(-.76, -.10, 1.10), waxis=(-.88, .10, -.45), footL=IDLE['footL'], footrL=IDLE['footrL'], footR=IDLE['footR'], footrR=IDLE['footrR']), RESET(3.0)]
LOOPS = ('Idle', 'Stalk')
WALK_T, STRIDE, STANCE = 1.8, .84, .62                                            # code should move him STRIDE / (STANCE * WALK_T) m/s
LEAD = dict(hips=.055, hipr=.055, spine=.025)                                     # hips first, then the back, the blade last


def fill(keys):
    out, cur = [], dict(IDLE)
    for t, k in keys:
        cur = dict(IDLE) if k is None else {**cur, **k}
        out.append((t, cur))
    return out


def controls(keys):
    keys = fill(keys)
    T = np.array([t for t, _ in keys])
    loop = None
    ch = {k: np.array([np.atleast_1d(np.asarray(c[k], float)) for _, c in keys]) for k in IDLE}
    q = []
    for ax, ed in zip(ch['waxis'], ch['wedge']):
        z = unit(ax); e = unit(ed - ed.dot(z) * z)
        r = Rot.from_matrix(np.stack([-e, np.cross(z, -e), z], 1)).as_quat()
        q.append(r if not q or r @ q[-1] >= 0 else -r)
    f = {k: PchipInterpolator(T, v) for k, v in ch.items() if k[:4] != 'foot'}
    f['q'] = PchipInterpolator(T, np.array(q))

    def at(t):
        c = {}
        for k, g in f.items():
            v = g(np.clip(t + LEAD.get(k, 0) * np.clip(min(t, T[-1] - t) / .25, 0, 1), 0, T[-1]))
            c[k] = v if v.size > 1 else float(v[0])
        R = Rot.from_quat(c.pop('q')).as_matrix()
        c['waxis'], c['wedge'] = R[:, 2], -R[:, 0]
        i = min(np.searchsorted(T, t, 'right') - 1, len(T) - 2)
        s = np.clip((t - T[i]) / (T[i + 1] - T[i]), 0, 1)
        for k in 'LR':
            a, b = ch['foot' + k][i:i + 2]
            d = np.linalg.norm((b - a)[:2])
            u = np.clip((s - .08) / .80, 0, 1); u = u * u * (3 - 2 * u)
            up = min(1, d / .3) * np.sin(np.pi * u)
            c['foot' + k] = a + (b - a) * u + (0, 0, .11 * up)
            a, b = ch['footr' + k][i:i + 2]
            c['footr' + k] = a + (b - a) * u + (16 * up, 0, 0)
        return c
    return at, T[-1]


def walk(t):
    ph = t / WALK_T * 2 * np.pi
    c = {k: (np.array(v, float) if isinstance(v, tuple) else v) for k, v in IDLE.items()}
    for s, o in (('L', 0.), ('R', .5)):
        u = (t / WALK_T + o) % 1
        x = .02 if s == 'L' else -.05
        if u < STANCE:
            k = u / STANCE
            y, z, p = -STRIDE / 2 + STRIDE * k, 0, -14 * max(0, 1 - k / .12) + 30 * np.clip((k - .72) / .28, 0, 1) ** 1.5
        else:
            k = (u - STANCE) / (1 - STANCE); e = k * k * (3 - 2 * k)
            y, z, p = STRIDE / 2 - STRIDE * e, .10 * np.sin(np.pi * k) ** 1.2, 30 * (1 - min(1, k / .6)) ** 1.2 - 14 * np.clip((k - .6) / .4, 0, 1)
        c['foot' + s], c['footr' + s] = V(x, y + .06, z + (.065 * np.clip(-p / 14, 0, 1))), V(p, 0, 8 if s == 'L' else -14)
    s1, c1, c2 = np.sin(ph), np.cos(ph), np.cos(2 * ph - .5)
    c['hips'] = V(.045 * np.sin(ph - .15), .02 + .015 * c2, -.13 - .030 * c2)
    c['hipr'] = V(8, -3.5 * s1, -9 * c1 - 4)
    c['spine'] = V(11 + 2 * np.cos(2 * ph - 1.1), 3.5 * np.sin(ph - .4) - 3, 12 * np.cos(ph - .35) - 2)
    c['head'] = V(-12 - 2 * np.cos(2 * ph - 1.6), -2.5 * np.sin(ph - .6), -5 * np.cos(ph - .5) + 6)
    c['lh'] = V(.66, -.18 + .20 * np.cos(ph - .5), 1.24 + .04 * np.cos(ph - .5))
    pull = np.cos(ph - .9)
    c['wpos'] = V(-.72, .20 + .05 * pull, 1.00 - .015 * c2)
    c['waxis'], c['wedge'] = V(-.42 - .05 * np.sin(ph - 1.2), .72, -.5), V(-.12 * np.sin(ph - 1.2) - .1, 0, -1)
    return c


BL = np.array([(-.25, y, z) for y in (-.03, .03) for z in (.32, 1., 1.72)] + [(.12, 0, z) for z in (.32, 1.05, 1.86)] + [(-.12, 0, 1.86), (.2, 0, 1.42), (.2, 0, .62)])      # blade outline, weapon frame
blade = lambda M: (BL @ WR.T + WO) @ M['Weapon'][:3, :3].T + M['Weapon'][:3, 3]


def grounded(c):
    """tilt the blade so its lowest corner rests on, or never goes under, the floor"""
    ax, ed = unit(np.asarray(c['waxis'], float)), np.asarray(c['wedge'], float)
    h = unit(ax * (1, 1, 0) + 1e-6)
    a0 = np.arctan2(ax[2], ax @ h)
    side = np.cross(h, Z)

    def low(a):
        R = Rot.from_rotvec(side * (a - a0)).as_matrix()
        k = {**c, 'waxis': R @ ax, 'wedge': R @ ed}
        M = solve(k)
        return blade(M)[:, 2].min(), M
    z0, M = low(a0)
    lo = -c['sink']
    d = np.clip(c['drag'], 0, 1)
    if z0 >= lo and d < .01:
        return M
    a, b = -1.45, 1.2
    for _ in range(14):
        m = (a + b) / 2
        a, b = (m, b) if low(m)[0] < lo else (a, m)
    if z0 < lo:
        return low(b)[1]
    return low(a0 + (b - a0) * d)[1]


def capsules(M):
    out = [(tp(M[n], B[n][1]), tp(M[n], B[n][2]), r) for n, r in (('Hips', .20), ('Spine1', .18), ('Spine2', .21), ('Spine3', .22), ('Head', .16), ('Thigh.L', .11), ('Thigh.R', .11), ('Shin.L', .10), ('Shin.R', .10), ('UpperArm.L', .09), ('Forearm.L', .08))]
    return out


def seg_d(p, a, b):
    d = b - a
    return np.linalg.norm(p - a - np.clip((p - a) @ d / (d @ d), 0, 1)[..., None] * d, axis=-1)


# ---------------------------------------------------------------- cloth chains
def cloth(MS, loop, start=None, settle=0):
    """springs on the cloak and tabard chains, run over the solved body; returns the final chain points"""
    T = len(MS)
    pts0 = {c: np.array(p) for c, p in CH.items()}
    L = {c: np.linalg.norm(np.diff(p, axis=0), axis=1) for c, p in pts0.items()}
    par = {c: ('Hips' if c[:6] == 'Tabard' else 'Spine3') for c in CH}
    seq = list(range(T)) * (4 if loop else 1)
    if start is None and not loop:
        seq = [0] * 60 + seq
    X = {c: np.array([tp(MS[seq[0]][par[c]], p) for p in pts0[c]]) for c in CH} if start is None else {c: start[c].copy() for c in CH}
    X0 = {c: X[c].copy() for c in CH}
    out = [None] * T
    SUB = 4
    for fi, i in enumerate(seq):
        M, Mp = MS[i], MS[seq[max(0, fi - 1)]]
        for sb in range(SUB):
            k = (sb + 1) / SUB
            caps = [(a0 + (a - a0) * k, b0 + (b - b0) * k, r) for (a, b, r), (a0, b0, _) in zip(capsules(M), capsules(Mp))]
            for c in CH:
                A = tp(M[par[c]], pts0[c][0]) * k + tp(Mp[par[c]], pts0[c][0]) * (1 - k)
                R = M[par[c]][:3, :3]
                yaw = np.arctan2(-(R @ V(0, -1, 0))[0], -(R @ V(0, -1, 0))[1]) * -1
                Ry = Rot.from_euler('z', yaw).as_matrix()
                x, x0 = X[c], X0[c]
                v = (x - x0) * (.955 if c[:6] != 'Tabard' else .93)
                X0[c] = x.copy()
                x = x + v + V(0, 0, -9.8) * (1 / FPS / SUB) ** 2 * .8
                x[0] = A
                for j in range(1, len(x)):
                    d = pts0[c][j] - pts0[c][j - 1]
                    s = .85 if j == 1 and c[:6] != 'Tabard' else .35                 # the top of the cloak lies on the back
                    goal = x[j - 1] + (s * (R @ d) + (1 - s) * (Ry @ d))
                    x[j] += (goal - x[j]) * (.12 if c[:6] == 'Tabard' else .30 if j == 1 else .10 / j)
                    back = R @ V(0, -1 if c == 'Tabard' else 1, 0)
                    for a, b, r in caps[:4] + caps[5:9]:                            # stay on the outside of the body
                        r = r + (.05 if c[:6] != 'Tabard' else .035)
                        q = a + np.clip((x[j] - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1) * (b - a)
                        n = x[j] - q
                        l = np.linalg.norm(n)
                        if l < r:
                            n = unit(n / (l + 1e-6) + back * .8)
                            x[j] += n * (r - l) * .7
                    if x[j][2] < .06:                                           # what lands on the floor trails behind him
                        x[j] += back * (1, 1, 0) * (.06 - x[j][2]) * 1.5
                        x[j][2] = .06
                    d = x[j] - x[j - 1]
                    x[j] = x[j - 1] + d / np.linalg.norm(d) * L[c][j - 1]
                X[c] = x
        out[i] = {c: X[c].copy() for c in CH}
    return out


def chain_bones(M, X):
    for c, x in X.items():
        p = 'Hips' if c[:6] == 'Tabard' else 'Spine3'
        for i in range(len(x) - 1):
            n = f'{c}{i + 1}'
            R = M[p][:3, :3]
            d0, d1 = R @ unit(B[n][2] - B[n][1]), unit(x[i + 1] - x[i])
            ax = np.cross(d0, d1)
            s = np.linalg.norm(ax)
            Q = Rot.from_rotvec(ax / (s + 1e-9) * np.arctan2(s, d0 @ d1)).as_matrix() @ R
            M[n] = place(Q, B[n][1], x[i])
            p = n


def lift(M, X, skins):
    """raise chain points until the cloth itself, not just its bones, clears the floor"""
    for _ in range(10):
        chain_bones(M, X)
        done = True
        for v, t, w in skins:
            z = skin(v, t, w, M)[:, 2]
            for c in X:
                ids = [BI[f'{c}{i}'] for i in range(1, len(X[c]))]
                m = np.isin(t[:, 0], ids) & (z < .004)
                if m.any():
                    done = False
                    for j, bi in enumerate(ids, 1):
                        k = m & (t[:, 0] == bi)
                        if k.any():
                            X[c][j:, 2] += (.004 - z[k].min()) * .8
        if done:
            break


def clip(name, start, skins):
    if name == 'Stalk':
        at, dur = walk, WALK_T
    else:
        at, dur = controls(CLIPS[name])
    n = round(dur * FPS)
    MS = [grounded(at(i / FPS)) for i in range(n + 1)]
    if name in LOOPS:
        X = cloth(MS[:-1], True); X = X + [X[0]]
    else:
        X = cloth(MS, False, start)
        if name != 'Death':                                                 # settle into the idle cloth
            for j in range(18):
                w = 1 - j / 18; w = w * w * (3 - 2 * w)
                X[-1 - j] = {c: X[-1 - j][c] * (1 - w) + start[c] * w for c in X[0]}
        X[0] = {c: p.copy() for c, p in start.items()}
    for c in CH:                                                                 # take the frame-to-frame rattle out of the springs
        rel = np.array([x[c] - x[c][0] for x in X])
        for _ in range(2):
            p = np.concatenate([rel[-2:-1], rel, rel[1:2]]) if name in LOOPS else np.concatenate([rel[:1], rel, rel[-1:]])
            q = (p[:-2] + 2 * p[1:-1] + p[2:]) / 4
            rel = q if name in LOOPS else np.concatenate([rel[:1], q[1:-1], rel[-1:]])
        for x, d in zip(X, rel):
            x[c] = x[c][0] + d
    for M, x in zip(MS, X):
        lift(M, x, skins)
    # report: blade against body, floor, hand reach
    pen, fl, gap, slip, fs = (9, 0), (9, 0), (0, 0), (0, 0), (0, 0)
    for i, M in enumerate(MS):
        w = blade(M)
        a, b = (WR @ V(-.06, 0, .3) + WO), (WR @ V(-.06, 0, 1.8) + WO)
        ln = np.linspace(tp(M['Weapon'], a), tp(M['Weapon'], b), 16)
        d = min((seg_d(ln, p, q) - r - .10).min() for p, q, r in capsules(M))
        pen, fl = min(pen, (d, i)), min(fl, (w[:, 2].min(), i))
        c = at(i / FPS)
        gap = max(gap, (np.linalg.norm(tp(M['Weapon'], WO) - np.asarray(c['wpos'])), i))
        for s in 'LR':
            fs = max(fs, (np.linalg.norm(tp(M['Foot.' + s], J['toe' + s]) - J['toe' + s] - c['foot' + s]), i))
        if c['grip2'] > .97:
            slip = max(slip, (np.linalg.norm(tp(M['Hand.L'], J['wristL'] + hand_frame('L') @ GRIP) - tp(M['Weapon'], WO - WR[:, 2] * .24)), i))
    f = lambda x: f'{x[0] * 100:6.1f} cm @{x[1] / FPS:.2f}s'
    print(f'{name:22s}{n / FPS:5.2f}s  blade-body {f(pen)}  floor {f(fl)}  right-hand short {f(gap)}  left-grip gap {f(slip)}  foot off {f(fs)}', flush=True)
    return np.array([[M[b] for b in BN] for M in MS]), X[0]


if __name__ == '__main__':
    from sheet import low_skin
    S = low_skin()
    S = [S['cloak'], S['tabardF'], S['tabardB']]
    out = {}
    out['Idle'], x0 = clip('Idle', None, S)
    for n in ['Stalk'] + [k for k in CLIPS if k != 'Idle']:
        if len(sys.argv) < 2 or any(a in n for a in sys.argv[1:]):
            out[n] = clip(n, x0, S)[0]
    np.savez('/tmp/bl/anim.npz', **out)
