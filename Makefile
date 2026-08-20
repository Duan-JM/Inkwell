.PHONY: test verify-skills verify-generated verify-scripts regenerate package

test: verify-skills verify-generated verify-scripts

verify-skills:
	python3 scripts/verify_skills.py

verify-generated:
	python3 scripts/build_metadata.py --check

verify-scripts:
	git diff --check
	python3 -m py_compile scripts/*.py skills/pptx/scripts/pptx.py skills/pptx/scripts/inkwell_pptx/*.py
	python3 -m unittest discover -s tests
	bash -n scripts/*.sh

regenerate:
	python3 scripts/build_metadata.py

package:
	bash scripts/package-skill.sh
