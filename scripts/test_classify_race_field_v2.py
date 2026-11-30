import unittest
from classify_race_field_v2 import classify_field

class FieldTests(unittest.TestCase):
    def setUp(self):
        self.ids=[5264,101,102,103,104,105]
        self.racers=[{'number':i} for i in self.ids]
        self.registry={str(i):'female' for i in self.ids}
    def test_women(self):
        self.assertEqual(classify_field(self.racers,self.registry),'women')
    def test_mixed(self):
        self.registry['101']='male'
        self.assertEqual(classify_field(self.racers,self.registry),'mixed')
    def test_missing(self):
        del self.registry['101']
        self.assertEqual(classify_field(self.racers,self.registry),'unknown')
    def test_invalid_category(self):
        self.registry['101']='unknown'
        self.assertEqual(classify_field(self.racers,self.registry),'unknown')
    def test_incomplete(self):
        self.assertEqual(classify_field(self.racers[:5],self.registry),'unknown')
    def test_duplicate(self):
        self.assertEqual(classify_field(self.racers[:5]+[self.racers[0]],self.registry),'unknown')
    def test_missing_target(self):
        self.assertEqual(classify_field([{'number':999}]+self.racers[1:],self.registry),'unknown')
    def test_invalid_id(self):
        self.assertEqual(classify_field(self.racers[:5]+[{'number':True}],self.registry),'unknown')
    def test_all_male_conflict(self):
        self.assertEqual(classify_field(self.racers,{str(i):'male' for i in self.ids}),'unknown')

if __name__=='__main__':
    unittest.main()
