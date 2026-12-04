PYTHON ?= python3

.PHONY: test check replay mc

test:
	$(PYTHON) -m unittest discover -s imc-prosperity-backtester/tests -v

check:
	$(PYTHON) -m compileall -q ROUND_1 ROUND_2 ROUND_3 ROUND_4 ROUND_5 TUTORIAL_ROUND_1 imc-prosperity-backtester/prosperitybt imc-prosperity-backtester/prosperity4mcbt MarkMirror_R4_Backtester research-toolkit/backtester

replay:
	$(PYTHON) ROUND_5/round5_backtester.py replay ROUND_5/round5_final_submit.py --days 2 3 4 --timeline official --fill-model official --json-out backtests/round5_final_replay.json

mc:
	$(PYTHON) ROUND_5/round5_backtester.py mc ROUND_5/round5_final_submit.py --days 2 3 4 --timeline official --sessions 40 --seed 20260428 --json-out backtests/round5_final_mc.json
