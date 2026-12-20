FROM public.ecr.aws/lambda/python:3.12
COPY --from=ghcr.io/astral-sh/uv:0.11.11 /uv /bin/uv

COPY requirements.txt ${LAMBDA_TASK_ROOT}/
RUN uv pip install --no-cache --target ${LAMBDA_TASK_ROOT} \
    -r ${LAMBDA_TASK_ROOT}/requirements.txt

COPY app.py queries.py key_hashes.json index.html map.js ${LAMBDA_TASK_ROOT}/

CMD ["app.handler"]
