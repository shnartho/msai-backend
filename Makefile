SHELL := /usr/bin/bash

.PHONY: start back-dev dev-front s	

back-dev:
	cd backend && poetry run python test_local_handler.py

tf-init:
	cd infra/terraform && terraform init

tf-plan:
	cd infra/terraform && terraform init && export AWS_PROFILE="msai";terraform plan -var-file=vars/msai-prod.tfvars

tf-apply:
	cd infra/terraform && export AWS_PROFILE="msai";terraform apply -var-file=vars/msai-prod.tfvars

deploy-lambda: package-lambda
	cd infra/terraform && export AWS_PROFILE="msai";terraform apply -var-file=vars/msai-prod.tfvars

package-lambda:
	cd backend && poetry lock
	cd backend && poetry export -f requirements.txt --output requirements.txt
	cd backend && python -c "import os, shutil; shutil.rmtree('package', ignore_errors=True); os.makedirs('package', exist_ok=True)"
	cd backend && pip install -r requirements.txt --target package --upgrade
	cd backend && python -c "import shutil; [shutil.copy(f, 'package') for f in ['lambda_handler.py', 'api.py', 'repository.py', 'jwt_validation.py', 'auth.py']]"
	cd backend && python -c "import zipfile, os; z = zipfile.ZipFile('lambda-package.zip', 'w', zipfile.ZIP_DEFLATED); [z.write(os.path.join(root, f), os.path.relpath(os.path.join(root, f), 'package')) for root, dirs, files in os.walk('package') for f in files]; z.close()"