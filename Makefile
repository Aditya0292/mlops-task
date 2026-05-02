.PHONY: install run docker-build docker-run clean

# Local setup
install:
	pip install -r requirements.txt

# Run the pipeline locally
run:
	python run.py --input data.csv --config config.yaml --output metrics.json --log-file run.log

# Docker automation
docker-build:
	docker build -t mlops-task .

docker-run:
	docker run --rm mlops-task

# Cleanup outputs
clean:
	rm -f metrics.json run.log
