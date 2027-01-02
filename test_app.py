"""Automated tests for the contract filler.

Covers document generation and downloads, company profile handling, batch
history, retries and the template library. Run with: python -m unittest
"""

import io
import tempfile
import unittest
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZipFile

import app
from data_generator import generate_datasets
from openpyxl import load_workbook

RECORDS = 10
PROFILE = {
    'company_name':'Orchard Demo Labs Pte. Ltd.',
    'company_address':'10 Example Walk, Singapore',
    'hr_representative_name':'Riley Tan',
    'hr_representative_title':'People Operations Manager',
    'hr_email':'internships@example.com',
    'governing_jurisdiction':'Singapore',
    'dispute_venue':'Singapore',
}


def rows_by_header(raw):
    sheet = load_workbook(io.BytesIO(raw)).active
    headers = [c.value for c in sheet[1]]
    return [dict(zip(headers,[c.value for c in row])) for row in sheet.iter_rows(min_row=2)]


def with_template_columns(raw):
    """The templates also use reply_by and test_id, which the generator does not make."""
    book = load_workbook(io.BytesIO(raw))
    sheet = book.active
    reply, test = sheet.max_column+1, sheet.max_column+2
    sheet.cell(1,reply,'reply_by')
    sheet.cell(1,test,'test_id')
    for row in range(2,sheet.max_row+1):
        sheet.cell(row,reply,'January 22, 2027')
        sheet.cell(row,test,f'TEST-{row}')
    buf = io.BytesIO()
    book.save(buf)
    return buf.getvalue()


def mixed_copy(raw):
    """Six good rows, three with errors, and one already generated."""
    book = load_workbook(io.BytesIO(raw))
    sheet = book.active
    column = {c.value:c.column for c in sheet[1]}
    status = sheet.max_column+1
    sheet.cell(1,status,'generation_status')
    sheet.cell(8,column['job_id'],'JOB-MISSING')
    sheet.cell(9,column['stipend_amount']).value = None
    sheet.cell(10,column['end_date'],'January 1, 2026')
    sheet.cell(11,status,'Generated')
    buf = io.BytesIO()
    book.save(buf)
    return buf.getvalue()


class BatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # A fixed seed gives the same fictional data on every run.
        with tempfile.TemporaryDirectory() as folder:
            interns, jobs = generate_datasets(RECORDS,folder,seed=42)
            cls.candidates = with_template_columns(interns.read_bytes())
            cls.jobs = jobs.read_bytes()
        cls.mixed = mixed_copy(cls.candidates)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(setattr,app,'LOCAL',app.LOCAL)
        self.addCleanup(app.SESSIONS.clear)
        self.addCleanup(app.BATCHES.clear)
        app.LOCAL = Path(folder.name)
        self.client = app.app.test_client()
        self.client.post('/profile',data=PROFILE)

    def batch(self, source=None, key='template3', retry=False):
        raw = source or self.candidates
        r=self.client.post('/upload',data={'key':key,'candidates':(io.BytesIO(raw),'list.xlsx'),
            'jobs':(io.BytesIO(self.jobs),'jobs.xlsx')})
        self.assertIn(b'mapping-form',r.data)
        sid=next(reversed(app.SESSIONS))
        d=app.SESSIONS[sid]
        self.assertFalse(d['manual'])
        form={'source__'+k:v['source'] for k,v in d['choices'].items()}
        if retry:
            form['regenerate']='yes'
        r=self.client.post('/generate/'+sid,data=form)
        self.assertIn(b' summary</h2>',r.data)
        self.bid=next(reversed(app.BATCHES))
        b=app.BATCHES[self.bid]
        needs_excel = any(item['status'] != 'Generated' for item in b['report'])
        self.assertEqual(b'>Download Status</a>' in r.data, needs_excel)
        guidance = b'Download Status file to review errors, correct any issues, and re-upload it without regenerating previously completed documents. ' if needs_excel else b''
        self.assertIn(b'<p>' + guidance + b'Each batch stays available in this browser for one hour while the app runs.</p>', r.data)
        self.assertEqual(b'Download all DOCX' in r.data, bool(b['contracts']))
        return sid,b

    def test_templates_and_downloads(self):
        for key in app.library():
            sid,d=self.batch(key=key)
            self.assertEqual(len(d['contracts']),10)
            url='/download/'+self.bid
            z=ZipFile(io.BytesIO(self.client.get(url).data))
            self.assertEqual(len(z.namelist()),10)
            first=z.namelist()[0]
            doc=z.read(first)
            self.assertFalse(app.find_tags(doc))
            xml=ZipFile(io.BytesIO(doc)).read('word/document.xml')
            person = rows_by_header(self.candidates)[0]
            job = next(j for j in rows_by_header(self.jobs) if j['job_id']==person['job_id'])
            for text in [person['intern_full_name'],job['job_title'],PROFILE['company_name']]:
                self.assertIn(escape(text).encode(),xml)
            self.assertEqual(self.client.get(url+'/'+first).data,doc)
            selected=self.client.post(url+'/selected',data={'filename':first})
            self.assertEqual(ZipFile(io.BytesIO(selected.data)).namelist(),[first])
            self.client.post('/batch/'+self.bid+'/delete')
            self.assertNotIn(sid,app.SESSIONS)
            self.assertEqual(self.client.get(url).status_code,404)

    def test_blank_profile_and_restore(self):
        self.client.post('/profile',data={'clear':'1'})
        sid,d=self.batch()
        self.assertEqual(len(d['contracts']),10)
        bid=self.bid
        self.assertIn(bid.encode(),self.client.get('/?view=results').data)
        other=app.app.test_client()
        for url in ['/status/'+bid,'/download/'+bid,'/details/'+sid]:
            r=other.get(url)
            self.assertNotIn(b'mapping-form" data',r.data)
        for url in ['/status/'+bid,'/download/'+bid]:
            self.assertEqual(other.get(url).status_code,404)
        d['created']-=3601
        self.assertNotIn(bid.encode(),self.client.get('/').data)
        self.assertEqual(self.client.get('/status/'+bid).status_code,404)

    def test_batch_history(self):
        self.batch()
        first=self.bid
        self.batch(self.mixed)
        second=self.bid
        html=self.client.get('/?view=results').data
        self.assertIn(b'Batch 2 summary',html)
        self.assertIn(first.encode(),html)
        older=self.client.get('/?view=results&batch='+first).data
        self.assertIn(b'Batch 1 summary',older)
        for bid,count in ((first,10),(second,6)):
            z=ZipFile(io.BytesIO(self.client.get('/download/'+bid).data))
            self.assertEqual(len(z.namelist()),count)
        self.client.post('/batch/'+second+'/delete')
        self.assertEqual(list(app.BATCHES),[first])

    def test_retry(self):
        sid,d=self.batch(self.mixed)
        self.assertEqual(len(d['contracts']),6)
        raw=self.client.get('/status/'+self.bid).data
        book=load_workbook(io.BytesIO(raw))
        sheet=book.active
        column={c.value:c.column for c in sheet[1]}
        self.assertEqual([r['generation_status'] for r in rows_by_header(raw)],['Generated']*6+['Error']*3+['Generated'])
        sheet.cell(8,column['job_id'],sheet.cell(2,column['job_id']).value)
        sheet.cell(9,column['stipend_amount'],sheet.cell(2,column['stipend_amount']).value)
        sheet.cell(10,column['end_date'],sheet.cell(2,column['end_date']).value)
        sheet.cell(10,column['start_date'],sheet.cell(2,column['start_date']).value)
        fixed=io.BytesIO()
        book.save(fixed)
        _,again=self.batch(fixed.getvalue())
        self.assertEqual(len(again['contracts']),3)
        self.assertEqual(rows_by_header(again['xlsx'])[0]['generated_at'],sheet.cell(2,column['generated_at']).value)
        self.assertEqual(len(self.batch(again['xlsx'])[1]['contracts']),0)
        self.assertEqual(len(self.batch(again['xlsx'],retry=True)[1]['contracts']),10)

    def test_library(self):
        raw=(app.BASE/'builtins'/'template3.docx').read_bytes()
        self.client.post('/library',data={'template':(io.BytesIO(raw),'Custom.docx')})
        key=next(k for k,v in app.library().items() if v[0]=='Custom.docx')
        self.assertEqual(len(self.batch(key=key)[1]['contracts']),10)
        self.client.post('/remove/'+key)
        self.assertNotIn(key,app.library())
        self.assertEqual([p.name for p in app.LOCAL.iterdir()],['profile.json'])
