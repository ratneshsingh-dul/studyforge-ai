const byId = id => document.getElementById(id);
fetch('/assets/evaluation-results.json').then(response => {if(!response.ok)throw Error('Report unavailable');return response.json();}).then(report => {
  const pct = (part,total) => total ? Math.round(part/total*100) : 0;
  byId('top-score').textContent = `${report.top_page_correct}/${report.answerable_questions}`;
  byId('top-note').textContent = `${pct(report.top_page_correct,report.answerable_questions)}% top-page accuracy on answerable questions`;
  byId('top-bar').style.width = pct(report.top_page_correct,report.answerable_questions)+'%';
  byId('abstain-score').textContent = `${report.unsupported_abstained}/${report.unsupported_questions}`;
  byId('abstain-note').textContent = `${pct(report.unsupported_abstained,report.unsupported_questions)}% correct abstention on unsupported questions`;
  byId('abstain-bar').style.width = pct(report.unsupported_abstained,report.unsupported_questions)+'%';
  byId('timing').textContent = `${report.bm25_baseline.top_page_correct}/${report.bm25_baseline.answerable_questions}`;
  byId('question-total').textContent = report.questions;
  for(const [key,id] of [['precision_at_1','precision-1'],['recall_at_1','recall-1'],['recall_at_3','recall-3'],['mrr','mrr'],['ndcg_at_3','ndcg-3']]){
    byId(id).textContent = report.metrics[key].toFixed(2);
  }
  byId('method').textContent = report.method;
  byId('evaluated-at').textContent = `Snapshot recorded ${new Date(report.evaluated_at_utc).toLocaleString()}. Timing varies by machine and run.`;
  for(const item of report.cases){
    const row=document.createElement('tr');
    const values=[item.question,item.expected_page ?? 'No answer',item.predicted_page ?? 'Abstained',item.correct?'Correct':'Miss'];
    values.forEach((value,index)=>{const cell=document.createElement('td');cell.textContent=value;if(index===3)cell.className=item.correct?'correct':'miss';row.append(cell);});
    byId('case-rows').append(row);
  }
}).catch(()=>{byId('case-rows').textContent='The evaluation report could not be loaded. Run the evaluation script to recreate it.';});
