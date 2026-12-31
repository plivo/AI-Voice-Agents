FROM dailyco/pipecat-base:0.4.9-py3.13

# Without these two, Pipecat Cloud can keep what callers say.
ENV PIPECAT_LOG_LEVEL=INFO
ENV PCC_WITHHOLD_CONTENT=true

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY *.py prompt.md ./
