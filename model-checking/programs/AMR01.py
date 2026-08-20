import TS_Generation as TG
def getvGOAL():
        Knowledge = ["forall p. dropped(p) implies delivered(p)",
                          "exists p. at(3) implies located(charging)",
                          "exists p. at(4) implies located(charging)",
                          "exists p. at(5) implies located(charging)",
                          "battery(1) implies safe_battery",
                          "battery(2) implies safe_battery",
                          "exists p. at(p) and not at(6) implies safe_location",
                          # Failure implication
                          "dock_failure implies fatal",
                          'dock_error implies fatal',
                          "pick_failure implies fatal",
                          "pick_error implies fatal",
                          "drop_failure implies fatal",
                          "drop_error implies fatal",
                          "charge_failure implies fatal",
                          "charge_error implies fatal",
                          "move_failure implies fatal",
                          "equal(0,0)",
                          "equal(1,1)",
                          "equal(2,2)",
                          "equal(3,3)",
                          "equal(4,4)",
                          "equal(5,5)",
                          "equal(6,6)",
                          "equal(Agent1,Agent1)",
                          "equal(Agent2,Agent2)",
                          "equal(Agent3,Agent3)",
                          "equal(_,_)",
                          "equal(charging,charging)"]
        Decisions = [
            # Ensure the decision-making module will not generate decisions before the revision of goals and beliefs when encountering errors.
            "a-goal-holding and not holding and docked(1) and not nonfatal and not pick_failure and not fatal implies pick",
            "a-goal-holding and not holding and docked(2) and not nonfatal and not pick_failure and not fatal implies pick",
            # From P1 to P0
            "a-goal-at(0) and at(1) and holding and assigned(0) and not fatal implies move1(1,0)",
            # From P2 to P0
            "a-goal-at(0) and at(2) and assigned(0) and holding and not nonfatal implies move1(2,0)",

            # From P0 to P3/4/5
            "a-goal-located(charging) and at(0) and assigned(3) implies move1(0,3)",
            "a-goal-located(charging) and at(0) and assigned(4) implies move1(0,4)",
            "a-goal-located(charging) and at(0) and assigned(5) implies move1(0,5)",

            # From P3/4/5 to P1
            "forall p. a-goal-at(1) and located(charging) and at(p) and assigned(1) implies move1(p,1)",

            # From P3/4/5 to P2
            "forall p. a-goal-at(2) and located(charging) and at(p) and assigned(2) implies move1(p,2)",

            # Request location permission.
            # From location 1 to location 0
            "a-goal-at(0) and at(1) and holding and not fatal and not assigned(0) implies RequestLocation(0)",
            # From location 0 to location 3/4/5
            "a-goal-located(charging) and at(0) and not fatal implies ResourceIdle",

            # From location 2 to location 0
            "a-goal-at(0) and at(2) and not nonfatal and not assigned(0) and holding and not fatal implies RequestLocation(0)",

            # From location 3/4/5 to location 1
            "a-goal-at(1) and located(charging) and not assigned(1) and not fatal implies RequestLocation(1)",

            # From location 3/4/5 to location 2
            "a-goal-at(2) and located(charging) and not assigned(2) and not fatal implies RequestLocation(2)",

            "forall p. a-goal-delivered(p) and at(p) and docked(p) and holding and not drop_failure and not fatal implies D(p)",

            "forall p. a-goal-battery(2) and assigned(p) and battery(1) and docked(p) and not fatal implies E(p)",
            "a-goal-located(charging) and at(5) and not fatal implies ResourceIdle",
            "exists x,y. reserved(x,y) implies CheckReleased"
        ]
        Outcomes = [
            "pick implies pickup_succ",
            "pick implies pickup_fail",
            # From P0 to P3/4/5
            "move1(0,3) implies move1_succ(0,3)",
            "move1(0,3) implies move1_fail(0,3)",
            "move1(0,3) implies move1_fail2(0,3)",
            "move1(0,4) implies move1_succ(0,4)",
            "move1(0,4) implies move1_fail(0,4)",
            "move1(0,4) implies move1_fail2(0,4)",
            "move1(0,5) implies move1_succ(0,5)",
            "move1(0,5) implies move1_fail(0,5)",
            "move1(0,5) implies move1_fail2(0,5)",

            # From docked location P2 to docked location P0
            "move1(2,0) implies move1_succ(2,0)",
            "move1(2,0) implies move1_fail(2,0)",
            "move1(2,0) implies move1_fail2(2,0)",

            # from docked location P1 to docked location P0
            "move1(1,0) implies move1_succ(1,0)",
            "move1(1,0) implies move1_fail(1,0)",
            "move1(1,0) implies move1_fail2(1,0)",

            # From P3/P4/P5 to P1
            "forall p. located(charging) and move1(p,1) and assigned(1) implies move1_succ(p,1)",
            "forall p. located(charging) and move1(p,1) and assigned(1) implies move1_fail(p,1)",
            "forall p. located(charging) and move1(p,1) and assigned(1) implies move1_fail2(p,1)",

            # From docked location: P3/P4/P5 to P2
            "forall p. located(charging) and move1(p,2) and assigned(2) implies move1_succ(p,2)",
            "forall p. located(charging) and move1(p,2) and assigned(2) implies move1_fail(p,2)",
            "forall p. located(charging) and move1(p,2) and assigned(2) implies move1_fail2(p,2)",

            "exists p. D(p) implies dropoff_succ(p)",
            "exists p. D(p) implies dropoff_fail(p)",
            "forall p. E(p) implies charging_succ(p)",
            "forall p. E(p) implies charging_fail(p)",

        ]
        Sent = [
            "ResourceIdle implies send!(Resource) idle(_)",
            "CheckReleased implies send?(allother) released(_)",
            "forall p. RequestLocation(p) and not fatal implies send!(Resource) idle(p)",
        ]

        # "forall y. M(y) implies send!(Resource) at(y)"

        Events = [
            # Fatal Failure handling
            "dock_failure implies insert dock_error",
            "pick_failure implies insert pick_error",
            "drop_failure implies insert drop_error",
            "charge_failure implies insert charge_error",
            "fatal implies drop allgoals",
            "fatal implies delete all",
            # Remove temporary goals
            "exists p. at(p) and dropped(0) and not equal(p,0) implies delete dropped(0)",
            "exists p. at(p) and delivered(0) and not equal(p,0) implies delete delivered(0)",
            # Release location permission for the fatal agent
            "forall z. exists x,y. sent!(x) at(y) and reserved(x,z) implies insert idle(z)",
            "forall x,z. exists y. sent!(x) at(y) and reserved(x,z) implies delete reserved(x,z)",
            # Normal event processing
            "forall x,z in D2 . exists y. sent!(x) idle(y) and idle(y) and not reserved(z,y) implies insert reserved(x,y)",
            "forall x. exists y. sent!(x) idle(y) and reserved(x,y) implies send:(x) assigned(y)",
            "forall y. exists x,z. sent!(x) idle(y) and reserved(z,y) and equal(x,z) implies delete idle(y)",
            "forall x,y. sent?(x) released(_) and released(y) implies send:(x) idle(y)",
            "forall y. exists x. sent?(x) released(_) and released(y) implies delete released(y)",
            "forall y. exists x. sent:(x) idle(y) implies insert idle(y)",
            "forall y. exists x. sent:(x) idle(y) implies delete reserved(x,y)",
            "forall x,z in D2 ,m in D1 . sent!(x) idle(_) and idle(3) and not reserved(z,3) and not reserved(x,m) implies insert reserved(x,3)",
            "forall x. sent!(x) idle(_) and idle(3) and reserved(x,3) implies send:(x) assigned(3)",
            "exists x. sent!(x) idle(_) and reserved(x,3) implies delete idle(3)",
            "forall x,z in D2 ,m in D1 . sent!(x) idle(_) and idle(4) and not reserved(z,4) and not reserved(x,m) implies insert reserved(x,4)",
            "forall x. sent!(x) idle(_) and idle(4) and reserved(x,4) implies send:(x) assigned(4)",
            "exists x. sent!(x) idle(_) and reserved(x,4) implies delete idle(4)",
            "forall x,z in D2 ,m in D1 . sent!(x) idle(_) and idle(5) and not reserved(z,5) and not reserved(x,m) implies insert reserved(x,5)",
            "forall x. sent!(x) idle(_) and idle(5) and reserved(x,5) implies send:(x) assigned(5)",
            "exists x. sent!(x) idle(_) and reserved(x,5) implies delete idle(5)",
            "forall y. exists x. sent:(x) assigned(y) implies insert assigned(y)",
            "forall p. exists s. a-goal-transport(s,p) implies adopt delivered(p)",
            "forall s. exists p. a-goal-transport(s,p) implies adopt at(s)",
            "forall p. exists s. a-goal-transport(s,p) implies adopt at(p)",
            "exists s,p. a-goal-delivered(p) implies adopt located(charging)",
            "exists p. a-goal-delivered(p) and not holding implies adopt holding",
            "forall s,p. a-goal-transport(s,p) implies drop transport(s,p)",

            # Add charging goals
            "at(3) and battery(1) implies adopt battery(2)",
            "at(4) and battery(1) implies adopt battery(2)",
            "at(5) and battery(1) implies adopt battery(2)"
        ]

        Effects = [
            "{pickup_succ and not holding} pickup_succ {holding}",
            "{pickup_fail} pickup_fail {pick_failure}",
            "{dropoff_succ(p) and holding} dropoff_succ(p) {dropped and not holding}",
            "{dropoff_fail(p)} dropoff_fail(p) {drop_failure}",
            # move1: from docked station to docked station
            "{move1_succ(x,y) and at(x) and docked(x)} move1_succ(x,y) {at(y) and not at(x) and not docked(x) and docked(y) and not assigned(x) and released(x)}",
            "{move1_fail(x,y)} move1_fail(x,y) {move_failure}",
            "{move1_fail2(x,y)} move1_fail2(x,y) {dock_failure}",
            # move2: from docked station to non-docked station
            "{move2_succ(x,y) and at(x) and docked(x)} move2_succ(x,y) {at(y) and not at(x) and not docked(x) and not assigned(x) and released(x)}",
            "{move2_fail(x,y)} move2_fail(x,y) {move_failure}",
            # move3: from non-docked station to docked station
            "{move3_succ(x,y) and at(x)} move3_succ(x,y) {at(y) and not at(x) and docked(y) and not assigned(x) and released(x)}",
            "{move3_fail(x,y)} move3_fail(x,y) {move_failure}",
            "{move3_fail2(x,y)} move3_fail2(x,y) {dock_failure}",
            # move4: from non-docked station to non-docked station
            "{move4_succ(x,y) and at(x)} move4_succ(x,y) {at(y) and not at(x) and not assigned(x) and released(x)}",
            "{move4_fail(x,y)} move4_fail(x,y) {move_failure}",
            "{charging_succ(p) and battery(1)} charging_succ(p) {battery(2) and not battery(1)}",
            "{charging_fail(p) and battery(1)} charging_fail(p) {charge_failure}"
        ]


        domain = {"D1": ["3", "4", "5"], "D2": ["Agent1", "Agent2", "Agent3"]}
        constants = ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "charging",
                     "allother", "all", '_', "Agent1", "Agent2", "Agent3", "Resource", "D"]

        belief_base1 = ["at(3)", "battery(1)", "docked(3)", "assigned(3)"]
        belief_base2 = ["at(4)", "battery(1)", "docked(4)", "assigned(4)"]
        belief_base3 = ["at(5)", "battery(1)", "docked(5)", "assigned(5)"]
        belief_base4 = ["idle(0)", "idle(1)", "idle(2)", "reserved(Agent1,3)", "reserved(Agent2,4)", "reserved(Agent3,5)"]
        goal_base1 = ['transport(1,0)']
        goal_base2 = ['transport(2,0)']
        goals1 = [goal_base1]*15
        goals2 = [goal_base2]*15
        goals3 = [goal_base2]*15
        goals4 = []
        resource_agents = ["Resource"]
        Resource = TG.Agent("Resource", belief_base4, goals4)
        Agent1 = TG.Agent("Agent1", belief_base1, goals1)
        Agent2 = TG.Agent("Agent2", belief_base2, goals2)
        Agent3 = TG.Agent("Agent3", belief_base3, goals3)
        MAS = [Agent1,Agent2,Agent3, Resource]
        prior_beliefs = []

        safety_properties = {"Agent1": ["safe_battery", "safe_location"],
                             "Agent2": ["safe_battery", "safe_location"],
                             "Agent3": ["safe_battery", "safe_location"]}
        Fatal_Failure_Messgaes = ['fatal']
        System_Failure_Messages = ['dock_failure', 'pick_failure', 'drop_failure', 'charge_failure', 'move_failure']
        error_properties = ["fatal",  'dock_failure', 'pick_failure', 'drop_failure', 'charge_failure', 'move_failure']
        Probability = {
            'pickup_succ': 0.8,
            'pickup_fail': 0.2,
            'dropoff_succ': 0.8,
            'dropoff_fail': 0.2,
            'move1_succ': 0.75,
            'move1_fail': 0.15,
            'move1_fail2': 0.10,
            'move2_succ': 0.85,
            'move2_fail': 0.15,
            'move3_succ': 0.75,
            'move3_fail': 0.15,
            'move3_fail2': 0.10,
            'move4_succ': 0.85,
            'move4_fail': 0.15,
            'charging_succ': 0.99,
            'charging_fail': 0.01,
        }

        return MAS, Knowledge, Decisions, Outcomes, Effects, Sent, Events, domain, constants, resource_agents, prior_beliefs, Fatal_Failure_Messgaes, System_Failure_Messages, safety_properties, Fatal_Failure_Messgaes, error_properties, Probability

