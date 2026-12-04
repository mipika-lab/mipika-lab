from build_analysis import other_course_finishes

rows=[
    dict(course=5,finish=3,_other_finishes=((1,1),(2,2),(3,4),(4,5),(5,3),(6,6))),
    dict(course=5,finish=1,_other_finishes=((1,3),(2,2),(3,4),(4,5),(5,1),(6,None))),
    dict(course=5,finish=None,_other_finishes=((1,1),(2,2))),
]
a=other_course_finishes(rows)
assert "5" not in a
assert a["1"]==dict(classified=2,wins=1,top2=1,top3=2)
assert a["2"]==dict(classified=2,wins=0,top2=2,top3=2)
assert a["6"]==dict(classified=1,wins=0,top2=0,top3=0)
assert other_course_finishes([])=={}
print("Conditional opponent rates OK")
