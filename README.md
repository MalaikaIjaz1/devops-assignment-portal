# Assignment Submission Portal — DevOps Lab Mid

A Flask "Assignment Submission Portal" with a Jenkins Controller/Agent CI pipeline.
Registration number: **fa22-bsc-014** (all Jenkins and Docker resource names are based on it).

## Project layout

```
app/                 Flask application (routes, validation, JSON storage)
templates/           Submission form and submission listing page
tests/               The three required automated test cases
receiver/            Local JSON report receiver (runs on the host, port 5001)
scripts/             generate_report.py + send_report.py used by the pipeline
docker/              Jenkins Agent image (git + python3 + pip + venv)
Jenkinsfile          Declarative pipeline with the seven required stages
docker-compose.yml   Jenkins Controller and Agent containers
```

## Task 1 — Run the application locally

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

Open <http://127.0.0.1:5000>. The portal accepts a student name, registration number,
assignment title and submission URL. Required fields and the URL are validated, valid
submissions are stored in `data/submissions.json` and every stored submission is listed
on the same page.

## Automated tests

```powershell
pytest -q
```

Exactly three tests run, matching the three required cases:

| Test | Expected result |
| --- | --- |
| `test_successful_submission_is_saved_and_listed` | Complete details + valid URL is saved and displayed |
| `test_submission_without_registration_number_is_rejected` | Missing registration number is rejected |
| `test_submission_with_invalid_url_is_rejected` | Invalid URL is rejected and not saved |

## Local report receiver

The receiver runs on the host, outside Docker, and writes `test-report.json`.

```powershell
python receiver/server.py
```

It listens on `0.0.0.0:5001` and exposes `POST /report`; the Jenkins Agent posts to
`http://host.docker.internal:5001/report`.

## Task 3 — Jenkins Controller and Agent (Docker)

Naming used everywhere (lowercase registration number):

| Component | Name |
| --- | --- |
| Controller container | `fa22-bsc-014-jenkins-controller` |
| Agent container | `fa22-bsc-014-jenkins-agent` |
| Agent node / label | `fa22-bsc-014-linux` |
| Pipeline job | `fa22-bsc-014-assignment-pipeline` |
| Controller volume | `fa22-bsc-014-jenkins-home` |
| Agent workspace volume | `fa22-bsc-014-agent-workspace` |
| Docker network | `fa22-bsc-014-jenkins-network` |

Both containers have CPU and memory limits (`cpus` / `mem_limit`), separate named
volumes and a dedicated bridge network.

### Bring the stack up

```powershell
Copy-Item .env.example .env      # then set JENKINS_AGENT_SECRET
docker compose config -q
docker compose up -d controller
```

1. Unlock Jenkins with `/var/jenkins_home/secrets/initialAdminPassword`
   (`docker exec fa22-bsc-014-jenkins-controller cat /var/jenkins_home/secrets/initialAdminPassword`),
   install the suggested plugins and create the admin user.
2. **Manage Jenkins → Nodes → Built-In Node → Configure → Number of executors = 0 → Save.**
   The controller must not execute builds.
3. **Manage Jenkins → Nodes → New Node**: permanent agent named `fa22-bsc-014-linux`,
   remote root `/home/jenkins/agent`, label `fa22-bsc-014-linux`, 1 executor,
   launch method *Launch agent by connecting it to the controller* (WebSocket),
   usage *Only build jobs with label expressions matching this node*.
4. Copy the generated secret into `.env` as `JENKINS_AGENT_SECRET`, fix the workspace
   volume ownership and start the agent:

```powershell
docker run --rm --user root -v fa22-bsc-014-agent-workspace:/home/jenkins/agent fa22-bsc-014-jenkins-agent chown -R 1000:1000 /home/jenkins/agent
docker compose up -d --build agent
```

5. Create the pipeline job `fa22-bsc-014-assignment-pipeline` with
   *Pipeline script from SCM*, SCM *Git*, the repository URL, branch `*/main`,
   script path `Jenkinsfile` and **Build Triggers → Poll SCM** set to `H/5 * * * *`.

## Task 4 — Pipeline

The `Jenkinsfile` runs on the `fa22-bsc-014-linux` agent with these stages:

1. **Checkout** — `checkout scm`
2. **Environment Check** — prints job name, build number and agent name
3. **Install Dependencies** — creates a virtualenv and installs `requirements.txt`
4. **Test** — runs pytest with `catchError`, recording the exit code in `pytest-exit-code.txt`
5. **Generate Report** — builds `test-report.json` from the JUnit XML and real counts
6. **Archive Artifacts** — archives `test-report.json` and `test-results.xml`
7. **Send Report** — posts the report to `http://host.docker.internal:5001/report`

Polling (`H/5 * * * *`, configured under the job's Build Triggers) triggers the build
automatically after a push. A failing test marks the build FAILED, while the report stages
still run, so the receiver always receives a report.

## Task 5 — Controller/Agent demonstration

```powershell
docker ps --format "table {{.Names}}\t{{.Status}}"
docker inspect fa22-bsc-014-jenkins-controller --format '{{.Name}} cpus={{.HostConfig.NanoCpus}} mem={{.HostConfig.Memory}}'
docker volume ls --filter name=fa22-bsc-014
docker network ls --filter name=fa22-bsc-014
docker stats --no-stream
```

Stopping `fa22-bsc-014-jenkins-agent` and pressing **Build Now** leaves the build waiting
in the queue (`'fa22-bsc-014-linux' is offline`); starting the container again makes the
queued build run on the agent.
