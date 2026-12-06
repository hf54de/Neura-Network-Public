"""Read-only, compact training journal with separated run blocks."""
from datetime import datetime
from copy import deepcopy
from PySide6.QtCore import Qt,QSize,QRect,QPointF
from PySide6.QtGui import QColor,QBrush,QPainter,QPen,QPolygonF,QPalette
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QTreeWidget,QTreeWidgetItem,QDialogButtonBox,
                              QAbstractItemView,QHeaderView,QMenu,QMessageBox,QStyledItemDelegate,
                              QHBoxLayout,QPushButton,QStyle,QStyleOptionViewItem)
from protocolparameters import import_parameters
from protocolchanges import target_event_presentation
from trainingrunnumbers import number_for_id, protocol_run_text


class WrappedRows(QStyledItemDelegate):
    def paint(self,painter,option,index):
        if not option.state & QStyle.StateFlag.State_Selected:
            super().paint(painter,option,index)
            return
        selected=QStyleOptionViewItem(option)
        self.initStyleOption(selected,index)
        # Stored header foreground/background roles must not override selection.
        blue=QColor(ProtocolTree.SELECTION_COLOR)
        selected.backgroundBrush=QBrush(blue)
        selected.palette.setColor(QPalette.ColorRole.Highlight,blue)
        selected.palette.setColor(QPalette.ColorRole.HighlightedText,QColor("#ffffff"))
        selected.palette.setColor(QPalette.ColorRole.Text,QColor("#ffffff"))
        style=selected.widget.style()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem,selected,painter,selected.widget)

    def sizeHint(self, option, index):
        tree=self.parent()
        text=str(index.data() or '')
        depth=0;ancestor=index.parent()
        while ancestor.isValid():depth+=1;ancestor=ancestor.parent()
        available=tree.viewport().width() if index.data(Qt.ItemDataRole.UserRole+1) else tree.columnWidth(index.column())
        width=max(80,available-(depth+1)*tree.indentation()-12)
        rect=option.fontMetrics.boundingRect(QRect(0,0,width,10000),Qt.TextFlag.TextWordWrap,text)
        return QSize(width,max(option.fontMetrics.height()+8,rect.height()+8))


class ProtocolTree(QTreeWidget):
    """Keep expand/collapse indicators visible in selected branch cells."""

    SELECTION_COLOR = "#1f5fae"

    def drawBranches(self,painter,rect,index):
        item=self.itemFromIndex(index)
        if item is None or not item.isSelected():
            super().drawBranches(painter,rect,index)
            return
        painter.save()
        try:
            painter.fillRect(rect,QColor(self.SELECTION_COLOR))
            if item.childCount():
                # Styling a branch background can suppress the native arrow.
                # Paint an explicit high-contrast chevron in the same hit area.
                x=rect.right()-self.indentation()/2+0.5
                y=rect.center().y()+0.5
                points=([QPointF(x-4,y-2),QPointF(x,y+2),QPointF(x+4,y-2)]
                        if item.isExpanded() else
                        [QPointF(x-2,y-4),QPointF(x+2,y),QPointF(x-2,y+4)])
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                pen=QPen(QColor("#ffffff"),1.5)
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                painter.setPen(pen)
                painter.drawPolyline(QPolygonF(points))
        finally:
            painter.restore()


class ProtocolTableDialog(QDialog):
    def __init__(self,journal,language,parent=None,training_dialog=None,history=None):
        super().__init__(parent)
        self.journal,self.language,self.training_dialog=journal,language,training_dialog
        self.history=deepcopy(list(history if history is not None else getattr(parent,"training_history",[])))
        self.t=language.text
        self.setWindowTitle(self.t('protocol.title'))
        self.setSizeGripEnabled(True)
        layout=QVBoxLayout(self)
        self.tree=ProtocolTree(self)
        self.tree.setColumnCount(2)
        self.tree.setHeaderLabels([self.t('protocol.table.entry'),self.t('protocol.table.value')])
        self.tree.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.tree.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tree.setToolTip(self.t('protocol.table.selection_hint'))
        self.tree.setStyleSheet(
            "QTreeWidget { show-decoration-selected: 1; "
            "selection-background-color: #1f5fae; selection-color: #ffffff; }"
            "QTreeWidget::item:selected, QTreeWidget::item:selected:!active { "
            "background: #1f5fae; color: #ffffff; border: none; }"
        )
        self.tree.setWordWrap(True)
        self.tree.setUniformRowHeights(False)
        self.tree.setItemDelegate(WrappedRows(self.tree))
        self.tree.header().setSectionResizeMode(0,QHeaderView.ResizeMode.Interactive)
        self.tree.header().setStretchLastSection(True)
        self.tree.setColumnWidth(0,215)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.context_menu)
        layout.addWidget(self.tree,1)
        actions=QHBoxLayout()
        self.delete_button=QPushButton(self.t('protocol.table.delete_selected'),self)
        self.delete_button.setAutoDefault(False)
        self.delete_button.setToolTip(self.t('protocol.table.delete'))
        self.delete_button.clicked.connect(self.delete_selected_blocks)
        actions.addWidget(self.delete_button)
        self.import_button=None
        if self.training_dialog is not None:
            self.import_button=QPushButton(self.t('protocol.table.import_selected'),self)
            self.import_button.setAutoDefault(False)
            self.import_button.setToolTip(self.t('protocol.import.action'))
            self.import_button.clicked.connect(self.import_selected_parameters)
            actions.addWidget(self.import_button)
        actions.addStretch(1)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.close_button=buttons.button(QDialogButtonBox.StandardButton.Close)
        self.close_button.setText(self.t('common.close'))
        self.rebuild_button=buttons.addButton(self.t('protocol.rebuild.action'),QDialogButtonBox.ButtonRole.ActionRole)
        self.rebuild_button.clicked.connect(self.rebuild_missing)
        buttons.rejected.connect(self.reject)
        actions.addWidget(buttons)
        layout.addLayout(actions)
        self.tree.itemSelectionChanged.connect(self.update_selection_actions)
        self.populate()
        # Detail values wrap instead of forcing a window as wide as the journal.
        self.resize(min(590,self.screen().availableGeometry().width()-40),
                    min(700,self.screen().availableGeometry().height()-80))

    @staticmethod
    def stamp(value):
        try:return datetime.fromisoformat(value).strftime('%d.%m.%Y %H:%M:%S')
        except (TypeError,ValueError):return str(value or '')

    def row(self,parent,label,value=''):
        item=QTreeWidgetItem(parent,[str(label).strip(),str(value).strip()])
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        return item

    def parameter_rows(self,parameters):
        t=self.t
        rows=[]
        for key in ('solver','weight_initialization','bias_initialization','initialize_network',
                    'learning_rate','momentum','error_limit','maximum_epochs','training_target_mode'):
            if key not in parameters or (key=='momentum' and parameters.get('solver')=='adam'):continue
            value=parameters[key]
            if key=='solver':value=t('adam.solver.'+str(value))
            elif key.endswith('_initialization'):
                value={'auto':t('training.initialization.auto_short'),'xavier':'Xavier/Glorot','he':'He','zero':'0'}.get(value,str(value))
            elif key=='initialize_network':value=t('common.yes' if value else 'common.no')
            elif key=='training_target_mode':value=t('training.view.target_'+str(value),epochs=parameters.get('training_section_epochs'))
            else:value=self.journal.format_value(value)
            rows.append((t('protocol.param.'+key),value))
        return rows

    def block_title(self, block):
        run_id = block.get('run_id')
        if run_id is None:
            return block['title']
        if not any(run.get('run_id') == run_id for run in self.history):
            return self.t('history.deleted_run')
        return self.t('history.chart.run', run=number_for_id(self.history, run_id))

    def populate(self):
        self.tree.clear()
        blocks=self.journal.blocks
        if not blocks:
            self.row(self.tree,self.t('protocol.table.empty'))
        for index,block in enumerate(blocks):
            if index:
                spacer=self.row(self.tree,'')
                spacer.setFlags(Qt.ItemFlag.NoItemFlags)
            header=self.row(self.tree,self.block_title(block),self.stamp(block['created']))
            header.setData(0,Qt.ItemDataRole.UserRole,block['id'])
            if block.get('reconstructed'):header.setText(0,header.text(0)+' · '+self.t('protocol.rebuild.tag'))
            for column in (0,1):
                header.setBackground(column,QBrush(QColor('#dce9f6')))
                header.setForeground(column,QBrush(QColor('#143554')))
                font=header.font(column);font.setBold(True);header.setFont(column,font)
            if block.get('reconstructed'):
                self.row(header,self.t('protocol.rebuild.note'))
            if block.get('rows'):
                section=self.row(header,self.t('protocol.table.network'))
                for label,value in block['rows']:
                    label = protocol_run_text(label, self.history, self.t)
                    item=self.row(section,label,value)
                    if not str(value).strip() and str(label).startswith(self.t('protocol.parent_run_suffix',run='').strip()):
                        item.setFirstColumnSpanned(True)
                        item.setData(0,Qt.ItemDataRole.UserRole+1,True)
                section.setExpanded(True)
            if block.get('parameters'):
                section=self.row(header,self.t('protocol.parameters'))
                for label,value in self.parameter_rows(block['parameters']):self.row(section,label,value)
                section.setExpanded(True)
            if block.get('result'):
                r=block['result'];section=self.row(header,self.t('protocol.result'),r.get('status',''))
                labels={'epochs':'protocol.result_epochs','elapsed_seconds':'training.result.elapsed',
                        'demonstration_wait_seconds':'training.demonstration.wait_time',
                        'mse':'MSE','maximum_error':'protocol.result_maximum'}
                for key,label in labels.items():
                    if key == 'demonstration_wait_seconds' and not r.get(key):continue
                    if key == 'elapsed_seconds' and r.get('demonstration_wait_seconds',0)>0:
                        label='training.demonstration.compute_label'
                    if key in r:self.row(section,self.t(label) if label!='MSE' else label,
                        self.journal.format_value(r[key])+(' s' if key in ('elapsed_seconds','demonstration_wait_seconds') else ''))
                if r.get('epochs',0)>0 and 'elapsed_seconds' in r:self.row(section,self.t('protocol.result_epoch_time'),
                    self.journal.format_value(r['elapsed_seconds']*1000/r['epochs'])+' ms')
                section.setExpanded(True)
            if block.get('events'):
                section=self.row(header,self.t('protocol.table.events'),len(block['events']))
                for event in block['events']:
                    if event.get('kind') == 'target' or event['title'] in (
                            'Trainingsziel geändert', 'Training target changed'):
                        title, rows = target_event_presentation(event, self.language)
                    else:
                        title, rows = event['title'], event.get('rows', [])
                        title = protocol_run_text(title, self.history, self.t)
                    e=self.row(section,self.stamp(event['time']),title)
                    e.setToolTip(1,title)
                    for label,value in rows:
                        self.row(e,protocol_run_text(label,self.history,self.t),value)
                section.setExpanded(True)
            header.setExpanded(index==len(blocks)-1)
        self.rebuild_button.setEnabled(bool(self.missing_runs()))
        self.update_selection_actions()

    def missing_runs(self):
        existing={b.get('run_id') for b in self.journal.blocks}
        return [r for r in self.history if type(r.get('run_id')) is int and r['run_id']>0 and r['run_id'] not in existing]

    def rebuild_missing(self):
        runs=self.missing_runs()
        if not runs:return
        question=QMessageBox(self)
        question.setWindowTitle(self.t('protocol.rebuild.action'))
        question.setText(self.t('protocol.rebuild.confirm',count=len(runs)))
        question.setStandardButtons(QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel)
        question.button(QMessageBox.StandardButton.Yes).setText(self.t('protocol.rebuild.apply'))
        question.button(QMessageBox.StandardButton.Cancel).setText(self.t('common.cancel'))
        question.setDefaultButton(QMessageBox.StandardButton.Cancel)
        result=question.exec();question.deleteLater()
        if result!=QMessageBox.StandardButton.Yes:return
        try:
            self.journal.reconstruct_runs(runs)
            self.populate()
        except (OSError,ValueError,TypeError) as error:
            QMessageBox.warning(self,self.t('protocol.title'),str(error))

    def block_for_header(self,item):
        if item is None or item.parent() is not None:return None
        block_id=item.data(0,Qt.ItemDataRole.UserRole)
        return next((b for b in self.journal.blocks if b['id']==block_id),None)

    def context_menu(self,position):
        item=self.tree.itemAt(position)
        block=self.block_for_header(item)
        if block is None:return
        if not item.isSelected():
            self.tree.clearSelection()
            item.setSelected(True)
        blocks=self.selected_blocks()
        menu=QMenu(self)
        apply=None
        if self.training_dialog is not None:
            apply=menu.addAction(self.t('protocol.import.action'))
            apply.setEnabled(self.can_import_parameters(blocks))
            menu.addSeparator()
        remove=menu.addAction(self.t('protocol.table.delete_many',count=len(blocks))
                              if len(blocks)>1 else self.t('protocol.table.delete'))
        action=menu.exec(self.tree.viewport().mapToGlobal(position))
        if apply is not None and action==apply:
            self.import_selected_parameters()
        elif action==remove:self.delete_blocks(blocks)
        menu.deleteLater()

    def selected_blocks(self):
        ids={item.data(0,Qt.ItemDataRole.UserRole) for item in self.tree.selectedItems()
             if item.parent() is None}
        return [block for block in self.journal.blocks if block['id'] in ids]

    def can_import_parameters(self,blocks):
        return (self.training_dialog is not None and len(blocks)==1
                and bool(blocks[0].get('parameters')) and not self.training_dialog.is_training)

    def update_selection_actions(self):
        blocks=self.selected_blocks()
        self.delete_button.setEnabled(bool(blocks))
        if self.import_button is not None:
            self.import_button.setEnabled(self.can_import_parameters(blocks))

    def import_selected_parameters(self):
        blocks=self.selected_blocks()
        if not self.can_import_parameters(blocks):return
        block=blocks[0]
        import_parameters(self.training_dialog,'',self,values=block['parameters'],
                          partial=bool(block.get('reconstructed')))

    def delete_selected_blocks(self):
        self.delete_blocks(self.selected_blocks())

    def delete_block(self,block):
        self.delete_blocks([block])

    def delete_blocks(self,blocks):
        ids={block['id'] for block in blocks}
        blocks=[block for block in self.journal.blocks if block['id'] in ids]
        if not blocks:return
        question=QMessageBox(self)
        question.setWindowTitle(self.t('protocol.table.delete_many',count=len(blocks))
                                if len(blocks)>1 else self.t('protocol.table.delete'))
        if len(blocks)==1:
            question.setText(self.t('protocol.table.delete_confirm',title=self.block_title(blocks[0])))
        else:
            question.setText(self.t('protocol.table.delete_many_confirm',count=len(blocks)))
            question.setDetailedText('\n'.join(self.block_title(block)+' · '+self.stamp(block['created'])
                                               for block in blocks))
        question.setStandardButtons(QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel)
        question.button(QMessageBox.StandardButton.Yes).setText(self.t('common.delete'))
        question.button(QMessageBox.StandardButton.Cancel).setText(self.t('common.cancel'))
        question.setDefaultButton(QMessageBox.StandardButton.Cancel)
        question.setEscapeButton(QMessageBox.StandardButton.Cancel)
        result=question.exec();question.deleteLater()
        if result!=QMessageBox.StandardButton.Yes:return
        try:
            self.journal.delete_blocks([block['id'] for block in blocks])
            self.populate()
        except (OSError,ValueError,TypeError) as error:
            QMessageBox.warning(self,self.t('protocol.title'),str(error))
