import stormpy
import time
path = "test1.pm"
start = time.time()
prism_program = stormpy.parse_prism_program(path)
formula_str_1 = "P=? [G ((p21 | p22 | p27 | p28 | p30 | p37 | p63 | p64 | p69 | p70 | p72 | p79 | p109 | p110 | p115 | p116 | p118 | p125 | false) | (true & ((p17 & p19 & true ) | p22) & ((p59 & p61 & true ) | p64) & ((p105 & p107 & true ) | p110)))]"
properties_1 = stormpy.parse_properties(formula_str_1, prism_program)
model_1 = stormpy.build_model(prism_program, properties_1)
result_1 = stormpy.model_checking(model_1, properties_1[0])
initial_state_1 = model_1.initial_states[0]
print(formula_str_1,'=',result_1.at(initial_state_1))
formula_str_2 = "P=? [(!p21 & !p22 & !p27 & !p28 & !p30 & !p37 & !p63 & !p64 & !p69 & !p70 & !p72 & !p79 & !p109 & !p110 & !p115 & !p116 & !p118 & !p125 & true) U (!p21 & !p22 & !p27 & !p28 & !p30 & !p37 & !p63 & !p64 & !p69 & !p70 & !p72 & !p79 & !p109 & !p110 & !p115 & !p116 & !p118 & !p125 & true & (s= 10 | s= 11 | s= 12 | s= 13 | s= 14 | s= 15 | s= 16 | s= 32 | s= 33 | s= 34 | s= 35 | s= 36 | s= 37 | s= 38 | s= 39 | s= 41 | s= 42 | s= 43 | s= 52 | s= 76 | s= 77 | s= 91 | s= 92 | s= 93 | s= 94 | s= 95 | s= 96 | s= 98 | s= 129 | s= 130 | s= 131 | s= 132 | s= 134 | s= 135 | s= 256))]"
properties_2 = stormpy.parse_properties(formula_str_2, prism_program)
model_2 = stormpy.build_model(prism_program, properties_2)
result_2 = stormpy.model_checking(model_2, properties_2[0])
initial_state_2 = model_2.initial_states[0]
print(formula_str_2,'=',result_2.at(initial_state_2))
end = time.time()
print(f"The time for PCTL model checking is: {end - start:.3f} seconds")
