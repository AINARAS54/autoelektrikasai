import unittest
from technical_research_engine import documented_registration, accumulate_sections, validate_procedure_steps, finalize_sections
from technical_task_engine import tasks
SRC={'id':'S1','url':'https://lemon-manuals.la/BMW/2019/i3%20Base/Battery%20replacement%20information/','document_text':'Vehicles with energy management systems (IBS, power module): Register battery change\nWhen installing a new vehicle battery, the battery must be registered and thus must also be registered with the vehicle electrical system.\nDiagnostic system:\nRegister battery change\nService functions\nBody\nVoltage supply\nRegister battery change'}
V={'brand':'BMW','model':'i3','year':'2019'}
class Regression(unittest.TestCase):
 def test_document(self):
  self.assertEqual(len(documented_registration([SRC],V)),2)
 def test_wrong_year(self):
  self.assertFalse(documented_registration([SRC],dict(V,year='2020')))
 def test_no_programming_voltage(self):
  self.assertNotIn('13',str(documented_registration([SRC],V)))
 def test_retry(self):
  rows=documented_registration([SRC],V); self.assertEqual(accumulate_sections(rows,[],[],[(rows[0][0],'missing')]),(rows,[]))
 def test_incomplete_sequence(self):
  self.assertTrue(validate_procedure_steps({'steps':[],'safety_confirmed':True,'status':'verified'},{} )[2])
 def test_safety_gate(self):
  self.assertFalse(finalize_sections([],[], 'replacement')[0])
 def test_routing(self):
  self.assertEqual([x[0] for x in tasks('BMW i3 2019. Kaip teisingai pakeisti ir užregistruoti 12 V akumuliatorių?')],['replacement','registration'])
if __name__=='__main__': unittest.main()
