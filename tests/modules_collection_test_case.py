from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING, ClassVar

from python_sbb_polarion.types import MediaType

from tests.collection_test_case import CollectionTestCase


if TYPE_CHECKING:
    from python_sbb_polarion.types import JsonDict


# The collection holds it at a revision, and its work item is changed after that
MODULE_A: str = "Testing/Collection Module A"
# The collection holds it at its latest revision. Its work item links to the one of module A and to the one of module B
MODULE_C: str = "Testing/Collection Module C"
WORK_ITEM_OF_MODULE_A: str = "EL-14497"
# Module B is not in the collection
WORK_ITEM_OF_MODULE_B: str = "EL-14499"
TITLE_IN_COLLECTION: str = "Work Item in Collection"
TITLE_AT_HEAD: str = "Work Item in Head"
# The document shows the description of its work item, and a link to the work item shows its title
DESCRIPTION_IN_COLLECTION: str = "The description the collection holds"
DESCRIPTION_AT_HEAD: str = "The description written after the collection was created"
# The pages of module A, which an export through the REST API and one through the browser both have to produce
PAGES_AT_HEAD: str = "test_collection_work_item_at_head"
PAGES_IN_COLLECTION: str = "test_collection_work_item_in_collection"
# The pages of module C, whose work item links to the other two
LINKS_AT_HEAD: str = "test_collection_linked_work_items_at_head"
LINKS_IN_COLLECTION: str = "test_collection_linked_work_items_in_collection"


class ModulesCollectionTestCase(CollectionTestCase):
    """A collection of three documents which tells the revision a work item is exported at.

    Module A is held at a revision and its work item is changed after that. Module C is held at its
    latest revision and links to that work item and to one of module B, which the collection does not hold.

    The work item can be changed once only, so the collection is made once for the run and every test
    class which needs it finds it here, whichever of them runs first.
    """

    collection_id: ClassVar[str | None] = None
    collection_revision: ClassVar[str]

    def setUp(self) -> None:
        super().setUp()
        if ModulesCollectionTestCase.collection_id is None:
            self._create_collection_and_change_work_item()

    def _create_collection_and_change_work_item(self) -> None:
        revision: str = self._latest_revision()
        ModulesCollectionTestCase.collection_revision = revision
        space_of_module_a: str
        name_of_module_a: str
        space_of_module_a, name_of_module_a = MODULE_A.split("/")
        space_of_module_c: str
        name_of_module_c: str
        space_of_module_c, name_of_module_c = MODULE_C.split("/")
        collection_id: str = self._create_collection(((space_of_module_a, name_of_module_a, revision), (space_of_module_c, name_of_module_c, None)))

        changed: JsonDict = {"title": TITLE_AT_HEAD, "description": {"type": MediaType.HTML, "value": DESCRIPTION_AT_HEAD}}
        self._assert_status(HTTPStatus.NO_CONTENT, self.polarion_api().update_workitem(self.project_id, WORK_ITEM_OF_MODULE_A, changed))

        self._wait_until_polarion_reads_the_collection(lambda: DESCRIPTION_IN_COLLECTION in self._export_text(MODULE_A, {"collection": collection_id}))
        # Not before everything is in place: a test which finds the collection takes the rest as given
        ModulesCollectionTestCase.collection_id = collection_id
