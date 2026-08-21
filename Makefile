.PHONY: test verify-skills verify-generated verify-scripts visual regenerate package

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

visual:
	mkdir -p tmp/visual
	set -e; for style in business editorial kami technical; do \
		python3 skills/pptx/scripts/pptx.py design tests/fixtures/visual-brief.json \
			--template $$style --output tmp/visual/$$style.html; \
	done
	python3 skills/pptx/scripts/pptx.py design tests/fixtures/kami-visual-catalog.json \
		--template kami --output tmp/visual/kami-catalog.html

regenerate:
	python3 scripts/build_metadata.py

package:
	bash scripts/package-skill.sh
