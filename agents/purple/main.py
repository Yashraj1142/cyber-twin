
from fastapi import FastAPI, HTTPException

from agents.purple.models.events import PurpleAnalysisRequest

from agents.purple.ingestion.red_ingestion import ingest_red_events
from agents.purple.ingestion.blue_ingestion import ingest_blue_events

from agents.purple.correlation.event_correlator import correlate_events

from agents.purple.analysis.gap_analyzer import analyze_detection_gaps
from agents.purple.analysis.mitre_mapper import map_red_events
from agents.purple.analysis.risk_analyzer import calculate_risk

from agents.purple.recommendations.ai_recommender import generate_recommendations

from agents.purple.scoring.security_scorer import calculate_security_score

from agents.purple.reporting.report_generator import generate_report


app = FastAPI(
    title="CYBER-TWIN Purple Agent",
    description="AI-powered security evaluation and detection gap analysis",
    version="1.0.0"
)


@app.get("/purple/health")
def health():

    return {
        "agent": "Purple Agent",
        "status": "running"
    }


@app.post("/purple/analyze")
def analyze(request: PurpleAnalysisRequest):

    try:

        # STEP 1: Receive and validate events

        red_events = ingest_red_events(
            request.red_events
        )

        blue_events = ingest_blue_events(
            request.blue_events
        )

        # STEP 2: Correlate Red and Blue events

        correlations = correlate_events(
            red_events,
            blue_events
        )

        # STEP 3: Identify detection gaps

        findings = analyze_detection_gaps(
            correlations
        )

        # STEP 4: MITRE ATT&CK mapping

        mitre_coverage = map_red_events(
            red_events
        )

        # STEP 5: Risk assessment

        risk = calculate_risk(
            findings,
            red_events
        )

        # STEP 6: Security scoring

        score = calculate_security_score(
            correlations
        )

        # STEP 7: AI recommendations

        recommendations = generate_recommendations(
            findings,
            mitre_coverage,
            correlations
        )

        # STEP 8: Generate report

        report = generate_report(
            simulation_id=request.simulation_id,
            correlations=correlations,
            findings=findings,
            recommendations=recommendations,
            risk=risk,
            score=score or {},
            mitre_coverage=mitre_coverage
        )

        return report

    except Exception as error:

        raise HTTPException(
            status_code=500,
            detail=str(error)
        )
