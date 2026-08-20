set on_failure_script_quits 1
read_model -i "test1.smv"
go
check_ctlspec
build_boolean_model
check_invar_ic3
quit
