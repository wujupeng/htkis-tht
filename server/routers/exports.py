from datetime import datetime
from io import BytesIO, StringIO
from typing import Optional
from fastapi import APIRouter, Depends, Response
from fastapi.responses import StreamingResponse, PlainTextResponse
from sqlalchemy.orm import Session
from server.database import get_db
from server.models import SensorData
from server.auth import get_current_user
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.graphics.shapes import Drawing
from reportlab.graphics.charts.linecharts import LineChart
from reportlab.graphics import renderPDF
from reportlab.lib import colors
import csv
import os

router = APIRouter(prefix="/api/export", tags=["export"])

def query_data(db: Session, start: Optional[datetime], end: Optional[datetime]) -> list[SensorData]:
    q = db.query(SensorData)
    if start:
        q = q.filter(SensorData.created_at >= start)
    if end:
        q = q.filter(SensorData.created_at <= end)
    return q.order_by(SensorData.created_at.asc()).all()

@router.get("/csv")
def export_csv(
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    rows = query_data(db, start, end)
    def generate():
        sio = StringIO()
        writer = csv.writer(sio)
        writer.writerow(["id", "temperature", "humidity", "source_url", "created_at"])
        for r in rows:
            writer.writerow([r.id, r.temperature, r.humidity, r.source_url, r.created_at.isoformat()])
        data = sio.getvalue().encode("utf-8")
        yield data
    headers = {"Content-Disposition": "attachment; filename=data.csv"}
    return StreamingResponse(generate(), media_type="text/csv", headers=headers)

@router.get("/pdf")
def export_pdf(
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    rows = query_data(db, start, end)
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    valid = [(r.created_at, r.temperature, r.humidity) for r in rows if r.temperature is not None and r.humidity is not None]
    c.setFont("Helvetica-Bold", 16)
    c.drawString(40, height - 40, "环境温度/湿度曲线")
    c.setFont("Helvetica", 10)
    if valid:
        ts = [v[0] for v in valid]
        tvals = [float(v[1]) for v in valid]
        hvals = [float(v[2]) for v in valid]
        tmin = min(tvals)
        tmax = max(tvals)
        tavg = sum(tvals) / len(tvals)
        hmin = min(hvals)
        hmax = max(hvals)
        havg = sum(hvals) / len(hvals)
        c.drawString(40, height - 60, f"样本数: {len(valid)}  时间范围: {ts[0].isoformat()} ~ {ts[-1].isoformat()}")
        c.drawString(40, height - 75, f"温度(℃) 平均: {tavg:.2f} 最小: {tmin:.2f} 最大: {tmax:.2f}")
        c.drawString(40, height - 90, f"湿度(%) 平均: {havg:.2f} 最小: {hmin:.2f} 最大: {hmax:.2f}")
        c.drawString(40, height - 105, "单位: ℃ / %")
        d = Drawing(width - 80, 260)
        chart = LineChart()
        chart.x = 40
        chart.y = 30
        chart.width = width - 160
        chart.height = 200
        chart.data = [tvals, hvals]
        chart.categoryAxis.categoryNames = [x.isoformat(timespec="minutes").replace("T", " ") for x in ts]
        ymin = min(tmin, hmin) - 5
        ymax = max(tmax, hmax) + 5
        chart.valueAxis.valueMin = ymin
        chart.valueAxis.valueMax = ymax
        chart.valueAxis.labels.fontName = "Helvetica"
        chart.valueAxis.labels.fontSize = 9
        chart.categoryAxis.labels.boxAnchor = "n"
        chart.categoryAxis.labels.fontName = "Helvetica"
        chart.categoryAxis.labels.fontSize = 8
        chart.categoryAxis.labels.angle = 30
        chart.lines[0].strokeColor = colors.Color(0.93,0.27,0.27)
        chart.lines[0].strokeWidth = 2
        chart.lines[1].strokeColor = colors.Color(0.23,0.51,0.96)
        chart.lines[1].strokeWidth = 2
        d.add(chart)
        renderPDF.draw(d, c, 40, height - 380)
    else:
        c.drawString(40, height - 60, "无有效数据，无法绘制曲线。")
        c.drawString(40, height - 75, "提示：仅在温度与湿度均有数值时计入曲线。")
    c.save()
    buf.seek(0)
    headers = {"Content-Disposition": "attachment; filename=data.pdf"}
    return StreamingResponse(buf, media_type="application/pdf", headers=headers)

@router.get("/log")
def export_log(date: Optional[str] = None, _user=Depends(get_current_user)):
    path = "logs/app.log"
    if not os.path.exists(path):
        return PlainTextResponse("", media_type="text/plain")
    if date:
        with open(path, "r", encoding="utf-8") as f:
            lines = [line for line in f if line.startswith(date)]
        content = ("\n".join(lines)).encode("utf-8")
    else:
        with open(path, "rb") as f:
            content = f.read()
    headers = {"Content-Disposition": "attachment; filename=app.log"}
    return Response(content=content, media_type="text/plain", headers=headers)
